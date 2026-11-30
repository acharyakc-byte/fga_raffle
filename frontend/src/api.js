
// API base URL
const API_BASE_URL = import.meta.env.VITE_API_URL || '';

// Tiny fetch wrapper
async function call(url, { method = 'GET', body, token } = {}) {
  const res = await fetch(`${API_BASE_URL}/api${url}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    const d = data.detail;
    throw new Error(
        Array.isArray(d) ? d.map((x) => x.msg).join(', ') : d || res.statusText
    );
  }

  return data;
}

export const api = {
  // public
  raffles: () => call('/raffles'),
  buy: (id, body) => call(`/raffles/${id}/checkout`, { method: 'POST', body }),
  sendCode: (id, email) => call(`/raffles/${id}/my-tickets/code`, { method: 'POST', body: { email } }),
  myTickets: (id, email, code) => call(`/raffles/${id}/my-tickets`, { method: 'POST', body: { email, code } }),
  resend: (email, raffle_id) => call('/tickets/resend', { method: 'POST', body: { email, raffle_id } }),

  // admin
  login: (password) => call('/admin/login', { method: 'POST', body: { password } }),
  adminRaffles: (token) => call('/admin/raffles', { token }),
  addRaffle: (token) => call('/admin/raffles', { method: 'POST', token }),
  saveRaffle: (token, id, body) => call(`/admin/raffles/${id}`, { method: 'PUT', body, token }),
  deleteRaffle: (token, id) => call(`/admin/raffles/${id}`, { method: 'DELETE', token }),
  tickets: (token, id) => call(`/admin/raffles/${id}/tickets`, { token }),
  draw: (token, id) => call(`/admin/raffles/${id}/draw`, { method: 'POST', token }),
};
