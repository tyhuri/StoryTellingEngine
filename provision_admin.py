from getpass import getpass
import os
import guest_accounts
import sharing
email = os.environ.get('STE_ADMIN_EMAIL', 'petroczi.gyorgy@gmail.com')
print('Create or reset the production administrator.')
print('Email:', email)
password = getpass('New admin password (input hidden): ')
confirm = getpass('Repeat password: ')
if password != confirm:
    raise SystemExit('Passwords do not match.')
if not 12 <= len(password) <= 128:
    raise SystemExit('Password must be 12-128 characters.')
guest_accounts.provision_admin(email, password)
sharing.write_state(True)
print('Administrator credential stored using Argon2id. Production guest access is enabled.')
