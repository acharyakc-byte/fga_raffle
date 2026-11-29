"""FGA Raffle API: several raffles (cards), each with its own price, ticket cap, prizes and rolling draw.
Run: uvicorn main:app --reload"""
import os, secrets, hmac, hashlib, time, smtplib, datetime as dt
from email.message import EmailMessage
import jwt
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, inspect, text, Column, Integer, String, Text, DateTime, Boolean, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from pdf_tickets import make_tickets_pdf

# NOTE: new default file name (raffle_v2.db) because the tables changed. Your old raffle.db is left untouched.
DB_URL = os.getenv("DATABASE_URL", "sqlite:///raffle_v2.db")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "0000")
SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")                 # leave empty to print emails in the terminal
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "maringantikc@gmail.com")
SMTP_PASS = os.getenv("SMTP_PASS", "spxlsveybhbqlbqz")
MAIL_FROM = os.getenv("MAIL_FROM", "raffle@example.com")
TONES = {"pink", "yellow", "blue", "green"}        # ticket paper colours

engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ---------- models ----------
class Raffle(Base):                                  # one card on the website
    __tablename__ = "raffles"
    id = Column(Integer, primary_key=True)
    title = Column(String)
    subtitle = Column(String, default="")
    price_cents = Column(Integer, default=500)
    cap = Column(Integer, default=100)
    tone = Column(String, default="pink")
    active = Column(Boolean, default=True)           # visible on the public site
    draw_at = Column(DateTime, nullable=True)        # when the draw happens (wall-clock time, no timezone)
    terms = Column(Text, default="")                  # terms and conditions shown in the info popup

class Prize(Base):
    __tablename__ = "prizes"
    id = Column(Integer, primary_key=True)
    raffle_id = Column(Integer, index=True)
    rank = Column(Integer)
    name = Column(String)
    value = Column(String, default="")

class Draw(Base):                                    # one round of a raffle; a new one opens after each draw
    __tablename__ = "draws"
    id = Column(Integer, primary_key=True)
    raffle_id = Column(Integer, index=True)
    status = Column(String, default="open")          # open | drawn
    drawn_at = Column(DateTime, nullable=True)

class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    draw_id = Column(Integer, index=True)
    number = Column(Integer)
    name = Column(String)
    email = Column(String)

class Winner(Base):
    __tablename__ = "winners"
    id = Column(Integer, primary_key=True)
    draw_id = Column(Integer, index=True)
    rank = Column(Integer)
    prize_name = Column(String)
    prize_value = Column(String)
    ticket_number = Column(Integer)
    name = Column(String)

class LoginCode(Base):                               # one-time code that proves a buyer owns an email address
    __tablename__ = "login_codes"
    id = Column(Integer, primary_key=True)
    email = Column(String, index=True)
    raffle_id = Column(Integer)
    code_hash = Column(String)                       # the code itself is never stored
    expires_at = Column(DateTime)
    attempts = Column(Integer, default=0)

Base.metadata.create_all(engine)

def ensure_columns():
    """create_all() never alters existing tables, so add the newer raffle columns to an older database.
    (Replace with Alembic migrations once the schema starts changing often.)"""
    have = {c["name"] for c in inspect(engine).get_columns("raffles")}
    with engine.begin() as con:
        if "draw_at" not in have:
            con.execute(text("ALTER TABLE raffles ADD COLUMN draw_at TIMESTAMP"))
        if "terms" not in have:
            con.execute(text("ALTER TABLE raffles ADD COLUMN terms TEXT"))
ensure_columns()

def new_raffle(db, title, subtitle, price_cents, cap, tone, prizes, active=True):
    r = Raffle(title=title, subtitle=subtitle, price_cents=price_cents, cap=cap, tone=tone, active=active)
    db.add(r); db.flush()
    db.add(Draw(raffle_id=r.id))
    for i, (n, v) in enumerate(prizes):
        db.add(Prize(raffle_id=r.id, rank=i, name=n, value=v))
    return r

def seed():
    with SessionLocal() as db:
        if not db.query(Raffle).first():
            new_raffle(db, "Cash Raffle", "Win up to $500", 500, 100, "pink",
                       [("Grand Prize", "$500 cash"), ("Second Prize", "$200 cash"), ("Third Prize", "$50 voucher")])
            new_raffle(db, "Hamper Raffle", "Gift hampers and vouchers", 300, 150, "yellow",
                       [("1st Prize", "Luxury hamper"), ("2nd Prize", "Gift hamper")])
            db.commit()
seed()

# ---------- app + helpers ----------
app = FastAPI(title="FGA Raffle API")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["*"], allow_headers=["*"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def admin_only(authorization: str = Header(default="")):
    try:
        jwt.decode(authorization.removeprefix("Bearer "), SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "Not authorised")

def get_raffle(db: Session, rid: int) -> Raffle:
    r = db.get(Raffle, rid)
    if not r:
        raise HTTPException(404, "Raffle not found")
    return r

def open_draw(db: Session, rid: int) -> Draw:
    return db.query(Draw).filter(Draw.raffle_id == rid, Draw.status == "open").order_by(Draw.id.desc()).first()

def sold_count(db: Session, draw_id: int) -> int:
    return db.query(func.count(Ticket.id)).filter(Ticket.draw_id == draw_id).scalar()

def raffle_out(db: Session, r: Raffle):
    last = db.query(Draw).filter(Draw.raffle_id == r.id, Draw.status == "drawn").order_by(Draw.id.desc()).first()
    winners = []
    if last:
        winners = [{"prize": w.prize_name, "number": w.ticket_number, "name": w.name}
                   for w in db.query(Winner).filter(Winner.draw_id == last.id).order_by(Winner.rank)]
    prizes = [{"name": p.name, "value": p.value} for p in db.query(Prize).filter(Prize.raffle_id == r.id).order_by(Prize.rank)]
    return {"id": r.id, "title": r.title, "subtitle": r.subtitle or "", "draw_at": r.draw_at.isoformat(timespec="minutes") if r.draw_at else None, "terms": r.terms or "", "price_cents": r.price_cents, "cap": r.cap,
            "tone": r.tone, "active": bool(r.active), "sold": sold_count(db, open_draw(db, r.id).id), "prizes": prizes,
            "last_winners": winners, "last_date": last.drawn_at.date().isoformat() if last else None}

# ---------- public ----------
@app.get("/api/raffles")
def list_raffles(db: Session = Depends(get_db)):
    return [raffle_out(db, r) for r in db.query(Raffle).filter(Raffle.active == True).order_by(Raffle.id)]  # noqa: E712

class Checkout(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    qty: int = Field(ge=1, le=50)

@app.post("/api/raffles/{rid}/checkout")
def checkout(rid: int, body: Checkout, db: Session = Depends(get_db)):
    # TODO: create a Stripe Checkout session here; issue tickets from the webhook after payment succeeds.
    check_email(body.email)
    r = get_raffle(db, rid)
    if not r.active:
        raise HTTPException(400, "This raffle is not open")
    d = open_draw(db, rid)
    sold = sold_count(db, d.id)
    if sold + body.qty > r.cap:
        raise HTTPException(400, f"Only {r.cap - sold} tickets left")
    top = db.query(func.max(Ticket.number)).filter(Ticket.draw_id == d.id).scalar() or 0
    tickets = [Ticket(draw_id=d.id, number=top + i + 1, name=body.name, email=body.email) for i in range(body.qty)]
    db.add_all(tickets); db.commit()
    emailed = email_tickets(db, r, tickets)   # False if the mail failed; the tickets are still booked
    return {"tickets": [t.number for t in tickets], "total_cents": body.qty * r.price_cents, "emailed": emailed}

# ---------- email tickets (PDF) ----------
_last_sent: dict[str, float] = {}   # in-memory limits (use Redis if you run several servers)
_hits: dict[str, list[float]] = {}

def rate_limit(key: str, limit: int, window: int):
    now = time.time()
    hits = [t for t in _hits.get(key, []) if now - t < window]
    if len(hits) >= limit:
        raise HTTPException(429, "Too many attempts. Please try again in a few minutes.")
    hits.append(now); _hits[key] = hits

def check_email(email: str):
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(400, "Please enter a valid email address")

def send_email(to: str, subject: str, body: str, pdf: bytes | None = None, filename: str = "tickets.pdf"):
    if not SMTP_HOST:   # dev mode: print the email and save the PDF to backend/outbox/ so you can open it
        print(f"[email stub] to={to}\nsubject={subject}\n{body}\n")
        if pdf:
            os.makedirs("outbox", exist_ok=True)
            path = os.path.join("outbox", f"{int(time.time())}-{filename}")
            with open(path, "wb") as f:
                f.write(pdf)
            print(f"[email stub] PDF saved to {path}")
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = MAIL_FROM, to, subject
    msg.set_content(body)
    if pdf:
        msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=filename)
    # port 465 = encrypted from the first byte (SMTP_SSL); 587/25 = start plain, then upgrade with STARTTLS
    client = (smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20) if SMTP_PORT == 465
              else smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20))
    with client as s:
        s.ehlo()
        if SMTP_PORT != 465:
            s.starttls()
            s.ehlo()
        if SMTP_USER:
            s.login(SMTP_USER, SMTP_PASS or "")
        s.send_message(msg)

def email_tickets(db: Session, r: Raffle, tix) -> bool:
    """Email these tickets as a PDF. Never raises, so a mail problem can't undo a purchase."""
    try:
        tix = sorted(tix, key=lambda t: t.number)
        prizes = [{"name": p.name, "value": p.value} for p in db.query(Prize).filter(Prize.raffle_id == r.id).order_by(Prize.rank)]
        info = {"title": r.title, "tone": r.tone, "price_cents": r.price_cents, "prizes": prizes}
        pdf = make_tickets_pdf(info, [{"number": t.number, "name": t.name} for t in tix])
        nums = "\n".join(f"  Ticket #{t.number:06d}" for t in tix)
        text = (f"Hi {tix[0].name},\n\nThanks for entering \"{r.title}\". Your tickets are attached as a PDF:\n\n{nums}\n\n"
                "Keep this email as proof of entry. Good luck!\n\nFGA Raffle")
        send_email(tix[0].email, f"Your FGA Raffle tickets - {r.title}", text, pdf, "FGA-Raffle-Tickets.pdf")
        return True
    except Exception as e:
        print("[email error]", repr(e))
        return False

# ---------- "View My Tickets": email a one-time code, then show the tickets ----------
CODE_MINUTES, CODE_MAX_TRIES = 10, 5

def utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"

def code_hash(email: str, code: str) -> str:
    return hmac.new(SECRET.encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()

class CodeRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)

@app.post("/api/raffles/{rid}/my-tickets/code")
def send_code(rid: int, body: CodeRequest, request: Request, db: Session = Depends(get_db)):
    """Step 1: email a 6-digit code, but only if that email really has tickets here.
    The answer is always the same, so nobody can use this to find out who has bought."""
    check_email(body.email)
    email = body.email.strip().lower()
    rate_limit("code-ip:" + client_ip(request), 10, 600)
    rate_limit(f"code:{rid}:{email}", 5, 3600)
    get_raffle(db, rid)
    db.query(LoginCode).filter(LoginCode.expires_at < utcnow()).delete()      # tidy up old codes
    has_tickets = (db.query(Ticket.id).filter(Ticket.draw_id == open_draw(db, rid).id, func.lower(Ticket.email) == email).first())
    if has_tickets:
        code = f"{secrets.randbelow(10**6):06d}"
        db.query(LoginCode).filter(LoginCode.email == email, LoginCode.raffle_id == rid).delete()
        db.add(LoginCode(email=email, raffle_id=rid, code_hash=code_hash(email, code),
                         expires_at=utcnow() + dt.timedelta(minutes=CODE_MINUTES)))
        db.commit()
        try:
            send_email(email, "Your FGA Raffle code",
                       f"Your code to view your raffle tickets is {code}\n\nIt expires in {CODE_MINUTES} minutes. "
                       "If you didn't ask for it, you can ignore this email.\n\nFGA Raffle")
        except Exception as e:
            print("[email error]", repr(e))
    db.commit()
    return {"ok": True}

class CodeVerify(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    code: str = Field(min_length=4, max_length=8)

@app.post("/api/raffles/{rid}/my-tickets")
def my_tickets(rid: int, body: CodeVerify, request: Request, db: Session = Depends(get_db)):
    """Step 2: check the code, then return that email's tickets for the raffle's current round."""
    rate_limit("verify-ip:" + client_ip(request), 30, 600)
    check_email(body.email)
    email = body.email.strip().lower()
    get_raffle(db, rid)
    bad = HTTPException(400, "That code is wrong or has expired. Please request a new one.")
    row = db.query(LoginCode).filter(LoginCode.email == email, LoginCode.raffle_id == rid).first()
    if not row or row.expires_at < utcnow():
        if row:
            db.delete(row); db.commit()
        raise bad
    row.attempts += 1
    if not hmac.compare_digest(row.code_hash, code_hash(email, body.code.strip())):
        if row.attempts >= CODE_MAX_TRIES:
            db.delete(row)                      # too many wrong guesses: this code is dead
        db.commit()
        raise bad
    db.delete(row); db.commit()                 # a code works once
    tix = (db.query(Ticket).filter(Ticket.draw_id == open_draw(db, rid).id, func.lower(Ticket.email) == email)
           .order_by(Ticket.number).all())
    return {"tickets": [{"number": t.number, "name": t.name} for t in tix]}

class ResendIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    raffle_id: int

@app.post("/api/tickets/resend")
def resend_tickets(body: ResendIn, db: Session = Depends(get_db)):
    check_email(body.email)
    email = body.email.strip().lower()
    rate_limit(f"resend:{email}", 10, 3600)
    key = f"{body.raffle_id}:{email}"
    if time.time() - _last_sent.get(key, 0) < 60:
        raise HTTPException(429, "Please wait a minute before requesting again")
    r = get_raffle(db, body.raffle_id)
    tix = (db.query(Ticket).filter(Ticket.draw_id == open_draw(db, r.id).id, func.lower(Ticket.email) == email)
           .order_by(Ticket.number).all())
    if tix:
        _last_sent[key] = time.time()
        if not email_tickets(db, r, tix):
            _last_sent.pop(key, None)
            raise HTTPException(502, "We couldn't send the email just now. Please try again shortly.")
    return {"ok": True}

# ---------- admin ----------
class Login(BaseModel):
    password: str

@app.post("/api/admin/login")
def login(body: Login):
    if not hmac.compare_digest(body.password, ADMIN_PASSWORD):
        raise HTTPException(401, "Wrong password")
    exp = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
    return {"token": jwt.encode({"sub": "admin", "exp": exp}, SECRET, algorithm="HS256")}

@app.get("/api/admin/raffles", dependencies=[Depends(admin_only)])
def admin_list(db: Session = Depends(get_db)):
    return [raffle_out(db, r) for r in db.query(Raffle).order_by(Raffle.id)]

@app.post("/api/admin/raffles", dependencies=[Depends(admin_only)])
def admin_add(db: Session = Depends(get_db)):
    # new raffles start hidden so you can set them up before they appear on the site
    r = new_raffle(db, "New raffle", "", 500, 100, "pink", [("1st Prize", "")], active=False)
    db.commit()
    return raffle_out(db, r)

class PrizeIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    value: str = Field(default="", max_length=80)

class RaffleIn(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    subtitle: str = Field(default="", max_length=100)
    price_cents: int = Field(ge=100)
    cap: int = Field(ge=1)
    tone: str = "pink"
    active: bool = True
    draw_at: str | None = None                       # 'YYYY-MM-DDTHH:MM' from the admin date picker, or empty
    terms: str = Field(default="", max_length=5000)
    prizes: list[PrizeIn]

def parse_draw_at(v: str | None):
    if not v:
        return None
    try:
        return dt.datetime.fromisoformat(v).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(400, "The draw date isn't valid")

@app.put("/api/admin/raffles/{rid}", dependencies=[Depends(admin_only)])
def admin_save(rid: int, body: RaffleIn, db: Session = Depends(get_db)):
    r = get_raffle(db, rid)
    if body.tone not in TONES:
        raise HTTPException(400, "Unknown ticket colour")
    if not body.prizes:
        raise HTTPException(400, "Add at least one prize")
    sold = sold_count(db, open_draw(db, rid).id)
    if body.cap < sold:
        raise HTTPException(400, f"Tickets per draw can't be below the {sold} already sold")
    r.title, r.subtitle, r.price_cents, r.cap, r.tone, r.active = body.title, body.subtitle, body.price_cents, body.cap, body.tone, body.active
    r.draw_at, r.terms = parse_draw_at(body.draw_at), body.terms.strip()
    db.query(Prize).filter(Prize.raffle_id == rid).delete()
    db.add_all([Prize(raffle_id=rid, rank=i, name=p.name, value=p.value) for i, p in enumerate(body.prizes)])
    db.commit()
    return raffle_out(db, r)

@app.delete("/api/admin/raffles/{rid}", dependencies=[Depends(admin_only)])
def admin_delete(rid: int, db: Session = Depends(get_db)):
    r = get_raffle(db, rid)
    draws = db.query(Draw).filter(Draw.raffle_id == rid).all()
    ids = [d.id for d in draws]
    if any(d.status == "drawn" for d in draws) or db.query(Ticket).filter(Ticket.draw_id.in_(ids)).count():
        raise HTTPException(400, "This raffle has sales or draw history. Untick 'Visible on website' to hide it instead.")
    db.query(Prize).filter(Prize.raffle_id == rid).delete()
    db.query(Draw).filter(Draw.raffle_id == rid).delete()
    db.delete(r); db.commit()
    return {"ok": True}

@app.get("/api/admin/raffles/{rid}/tickets", dependencies=[Depends(admin_only)])
def admin_tickets(rid: int, db: Session = Depends(get_db)):
    get_raffle(db, rid)
    tix = db.query(Ticket).filter(Ticket.draw_id == open_draw(db, rid).id).order_by(Ticket.number).all()
    return [{"number": t.number, "name": t.name, "email": t.email} for t in tix]

@app.post("/api/admin/raffles/{rid}/draw", dependencies=[Depends(admin_only)])
def admin_draw(rid: int, db: Session = Depends(get_db)):
    r = get_raffle(db, rid)
    d = open_draw(db, rid)
    pool = db.query(Ticket).filter(Ticket.draw_id == d.id).all()
    prizes = db.query(Prize).filter(Prize.raffle_id == rid).order_by(Prize.rank).all()
    if not prizes:
        raise HTTPException(400, "Add at least one prize first")
    if not pool:
        raise HTTPException(400, "No tickets sold")
    all_numbers = [t.number for t in pool]
    secrets.SystemRandom().shuffle(pool)            # cryptographically secure shuffle
    results = []
    for p, t in zip(prizes, pool):                  # one distinct ticket per prize
        db.add(Winner(draw_id=d.id, rank=p.rank, prize_name=p.name, prize_value=p.value, ticket_number=t.number, name=t.name))
        results.append({"prize": p.name, "value": p.value, "number": t.number, "name": t.name})
    d.status, d.drawn_at = "drawn", dt.datetime.now(dt.timezone.utc)
    db.add(Draw(raffle_id=rid))                     # open the next round
    r.draw_at = None                                # the date has passed; admin sets the next one
    db.commit()
    return {"results": results, "all_numbers": all_numbers}
