# StoryTellingEngine regression checklist

Status values: `untested`, `pass`, `fail`, `needs retest`.

| Area | Test | Expected behavior | Status |
|---|---|---|---|
| Admin / diagnostics / desktop + mobile | Open `/app`; inspect the header diagnostics. | Engine and Cloudflare sharing tunnel appear as two separate status fields. Each field has independent green/yellow/red state; a tunnel restart turns only the tunnel field blue. | untested |
| Admin / sharing | Open the Sharing pane and restart the tunnel. | Guest URL and sharing controls remain available; tunnel status is not duplicated in the Sharing pane; restart feedback remains visible. | untested |
| Guest / desktop + mobile | Open `/guest`. | No engine or Cloudflare tunnel diagnostic field or admin-only restart control is shown. | untested |
| Localhost / tunnel / domain | Check `/app` locally and through the active public guest URL. | Admin diagnostics render only on the admin page; public guest page remains limited to guest functionality. | untested |
