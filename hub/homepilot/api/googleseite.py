"""Die Seite, auf der man Google Home den Zugriff erlaubt (Punkt 767).

Google öffnet sie beim Verknüpfen in der Google-Home-App. Sie fragt nach
dem Kopplungscode aus der HomePilot-App - kein Benutzername, kein
Passwort: Diese Seite steht offen im Internet, und was man hier eintippt,
soll zehn Minuten später nichts mehr wert sein.

Eine einzelne, eingebettete Seite ohne Skripte und ohne Nachladen, wie
die Einladungsseite (``invitepage.py``) - aus demselben Grund.
"""

from __future__ import annotations

from html import escape

SEITE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>HomePilot mit Google Home verbinden</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: flex; align-items: center;
    justify-content: center; padding: 22px;
    background: #101318; color: #EDF0F5;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }}
  .card {{
    width: 100%; max-width: 420px; background: #191D24;
    border: 1px solid #2A303A; border-radius: 18px; padding: 24px;
  }}
  h1 {{ font-size: 21px; margin: 0 0 8px; }}
  p {{ color: #A9B1BE; line-height: 1.45; margin: 0 0 14px; font-size: 15px; }}
  ul {{ color: #A9B1BE; font-size: 14px; line-height: 1.5; padding-left: 20px; margin: 0 0 16px; }}
  label {{ display: block; font-size: 13px; color: #A9B1BE; margin-bottom: 6px; }}
  input {{
    width: 100%; padding: 14px; font-size: 24px; letter-spacing: 6px; text-align: center;
    background: #101318; color: #EDF0F5; border: 1px solid #2A303A; border-radius: 12px;
  }}
  button {{
    width: 100%; margin-top: 14px; padding: 14px; font-size: 16px; font-weight: 600;
    background: #4C8DF6; color: #fff; border: 0; border-radius: 12px;
  }}
  .fehler {{ color: #FF8A80; font-size: 14px; margin: 0 0 12px; }}
</style>
</head>
<body>
<form class="card" method="post" action="/oauth/authorize">
  <h1>Google Home verbinden</h1>
  <p>Google Home möchte dein Zuhause in HomePilot steuern:</p>
  <ul>
    <li>Lichter, Steckdosen und Storen sehen und schalten</li>
    <li>Szenen auslösen und Temperaturen ablesen</li>
    <li>Türschlösser und die Alarmanlage bleiben aussen vor</li>
  </ul>
  {fehler}
  <label for="code">Kopplungscode aus der HomePilot-App<br>
    (Einstellungen → Verbindungen → Sprachsteuerung über Google)</label>
  <input id="code" name="kopplungscode" inputmode="numeric" autocomplete="one-time-code"
         maxlength="9" required autofocus>
  <input type="hidden" name="client_id" value="{client_id}">
  <input type="hidden" name="redirect_uri" value="{redirect_uri}">
  <input type="hidden" name="state" value="{state}">
  <button type="submit">Erlauben</button>
</form>
</body>
</html>
"""

ABSAGE = """<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HomePilot</title></head>
<body style="font-family:sans-serif;background:#101318;color:#EDF0F5;padding:24px">
<h1 style="font-size:20px">Das hat nicht geklappt</h1><p>{grund}</p></body></html>
"""


def seite(client_id: str, redirect_uri: str, state: str, fehler: str = "") -> str:
    """Die Zustimmungsseite. Alles Fremde wird maskiert (rein, testbar)."""
    return SEITE.format(
        client_id=escape(client_id, quote=True),
        redirect_uri=escape(redirect_uri, quote=True),
        state=escape(state, quote=True),
        fehler=f'<p class="fehler">{escape(fehler)}</p>' if fehler else "",
    )


def absage(grund: str) -> str:
    return ABSAGE.format(grund=escape(grund))
