# StoryTellingEngine regression checklist

Status values: `untested`, `pass`, `fail`, `needs retest`.

| Area | Test | Expected behavior | Status |
|---|---|---|---|
| Admin / diagnostics / desktop + mobile | Open `/app`; inspect the header diagnostics. | Engine and Cloudflare sharing tunnel appear as two separate status fields. Each field has independent green/yellow/red state; a tunnel restart turns only the tunnel field blue. | untested |
| Admin / sharing | Open the Sharing pane and restart the tunnel. | Guest URL and sharing controls remain available; tunnel status is not duplicated in the Sharing pane; restart feedback remains visible. | untested |
| Admin / tunnel URL refresh | Restart the Quick Tunnel and inspect the active public URL in admin diagnostics. | The displayed URL changes to the newly issued trycloudflare.com hostname; the previous URL is no longer advertised as active. | needs retest |
| Guest login / desktop + mobile | Open `/guest` while logged out; inspect the username, password and recovery-email fields at desktop and mobile widths; toggle password visibility. | Username, password and email fields are stacked vertically; password input uses the available row width with a compact eye button and does not shrink or overflow. | untested |
| Guest logout / desktop + mobile | Log in and navigate between profile, story and library pages. Use the logout control. | A visible logout button is available across all logged-in guest pages; it clears the guest session and returns to the login form. | untested |
| Guest login keyboard / desktop + mobile | While logged out, press Enter in the password or recovery-email field, then separately in the username field. | Enter in password or recovery-email triggers login without reload; Enter in username does not submit. | untested |
| Guest / desktop + mobile | Open `/guest`. | No engine or Cloudflare tunnel diagnostic field or admin-only restart control is shown. | untested |
| Localhost / tunnel / domain | Check `/app` locally and through the active public guest URL. | Admin diagnostics render only on the admin page; public guest page remains limited to guest functionality. | untested |
| Guest privacy / desktop + mobile | Open the guest page while logged out and logged in, then open the guest character page; follow the privacy link from the login pane and footer. Open the contact email link. | Privacy policy loads at /privacy; login pane and persistent footer links work at desktop and mobile widths; controller name, postal address and mailto contact are displayed correctly. | needs retest |
| Privacy route / server process | After updating the application code, verify the running process serves the current app module; request `/privacy` locally. | The active server uses the current project code and `/privacy` returns HTTP 200 instead of a stale-process 404. | pass |
| Cloudflare / public privacy route | Request `/privacy` through the active Cloudflare guest URL. | The Cloudflare access middleware allows `/privacy`; the privacy policy returns HTTP 200. | pass |
| Cloudflare / public guest route | Request `/guest` through the active Cloudflare guest URL. | The guest page returns HTTP 200 when external sharing is enabled. | pass |
| Cloudflare / admin route protection | Request `/app` through the active Cloudflare guest URL. | Admin-only `/app` remains blocked with HTTP 404; no admin page content is exposed. | pass |
| Generated-content disclaimer | Open `/privacy` and inspect section 10. | Clearly states that AI-generated text/audio may be inaccurate or unlawful, is not pre-reviewed or endorsed, places verification and use responsibility on the user, and limits the disclaimer to what applicable law permits. | needs retest |
