# Sending the raffle emails with Microsoft 365 (Graph API)

The app signs in as itself (no mailbox password) and sends mail as one mailbox you choose. You need Entra admin and Exchange admin access.

## 1. Create a mailbox to send from
Exchange admin center > Recipients > Mailboxes > **Add a shared mailbox**, for example `raffle@yourdomain.com`. A shared mailbox needs no licence.

## 2. Register the app (Entra admin center)
1. Entra ID > App registrations > **New registration**. Name: `FGA Raffle Mailer`. Single tenant. No redirect URI.
2. On the Overview page copy the **Application (client) ID** and the **Directory (tenant) ID**.
3. Certificates & secrets > **New client secret**. Choose an expiry, then copy the secret **Value** straight away (not the Secret ID). Put the expiry date in your calendar: when it expires, emails stop.
4. Do **not** add Mail.Send under API permissions. In this setup the permission is granted in Exchange (step 4), limited to one mailbox. An Entra grant would cover every mailbox in the tenant, so remove it if it is there.
5. Entra ID > **Enterprise applications** > search `FGA Raffle Mailer` > copy its **Object ID**. This is different from the Object ID on the App registrations page.

## 3. Settings for the app
```
MAIL_PROVIDER=graph
GRAPH_TENANT_ID=<Directory (tenant) ID>
GRAPH_CLIENT_ID=<Application (client) ID>
GRAPH_CLIENT_SECRET=<secret Value>
MAIL_FROM=raffle@yourdomain.com
```
Set them in PowerShell for a local test, or as environment variables on the host.

## 4. Allow the app to send as that one mailbox only (Exchange Online RBAC for Applications)
Run as someone in the Organization Management role group:
```powershell
Install-Module ExchangeOnlineManagement      # once
Connect-ExchangeOnline

New-ServicePrincipal -AppId <client ID> -ObjectId <Enterprise application Object ID> -DisplayName "FGA Raffle Mailer"
New-ManagementScope -Name "FGA Raffle mailbox" -RecipientRestrictionFilter "PrimarySmtpAddress -eq 'raffle@yourdomain.com'"
New-ManagementRoleAssignment -App "FGA Raffle Mailer" -Role "Application Mail.Send" -CustomResourceScope "FGA Raffle mailbox"

# check: first should say InScope True, second False
Test-ServicePrincipalAuthorization -Identity "FGA Raffle Mailer" -Resource raffle@yourdomain.com
Test-ServicePrincipalAuthorization -Identity "FGA Raffle Mailer" -Resource someone.else@yourdomain.com
```
The permission can take 30 minutes to 2 hours to start working.

## 5. Test
```
python test_mail.py you@example.com
```
It sends a sample ticket PDF. The backend also prints `[mail] Microsoft Graph as raffle@yourdomain.com` at startup.

## Troubleshooting
- **HTTP 403 "Access is denied":** the role assignment is missing, the mailbox does not match the scope, or the 30 minute to 2 hour delay has not passed. Run the two `Test-ServicePrincipalAuthorization` commands.
- **AADSTS7000215 (invalid client secret):** you copied the Secret ID instead of the Value, or the secret expired. Create a new secret.
- **AADSTS700016 / unknown application:** wrong client ID or tenant ID.
- **404 from Graph:** `MAIL_FROM` is not a mailbox in your tenant.
- **Email stops after months:** the client secret expired.
