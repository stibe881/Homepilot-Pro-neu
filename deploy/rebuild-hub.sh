#!/usr/bin/env bash
# Baut das Hub-Abbild frisch aus dem Repository und räumt das alte weg -
# der ganze manuelle Dreisatz (stop/rm/clone/build) in einem Befehl, für
# den Fall, dass "Update the stack" in Portainer den neuesten Commit nicht
# selbst zieht.
#
# ── Einmalige Einrichtung auf dem Docker-Host ──────────────────────────
#
#   sudo mkdir -p /opt/homepilot
#   sudo nano /opt/homepilot/github-credentials.env
#
# Dort rein (GitHub-Benutzername + ein Personal Access Token mit
# Lesezugriff auf dieses private Repository):
#
#   GITHUB_USER=dein-github-benutzername
#   GITHUB_TOKEN=dein-personal-access-token
#
#   sudo chmod 600 /opt/homepilot/github-credentials.env
#
# Dieses Skript selbst nach /opt/homepilot/rebuild-hub.sh kopieren
# (Inhalt aus dem Repository oder direkt von hier) und ausführbar machen:
#
#   sudo chmod +x /opt/homepilot/rebuild-hub.sh
#
# ── Ab dann bei jedem Update ────────────────────────────────────────────
#
#   sudo /opt/homepilot/rebuild-hub.sh
#
# ...und danach in Portainer einmal Stacks → homepilot → "Update the
# stack" → Deploy klicken, damit der Container das frische Abbild nutzt.
#
# ── Wegweiser durch die ~740 Zeilen ─────────────────────────────────────
#
# Das Skript ist lang, weil es die ganze Auslieferung trägt. Die Abschnitte
# (suchbar über «── Titel ──»):
#
#   Selbst-Auffrischung   Das Skript holt sich zuerst selbst den neuesten
#                         Stand – Änderungen daran greifen deshalb erst
#                         beim ÜBERNÄCHSTEN Lauf.
#   Platzmessung          Vor dem Bau prüfen, ob die Platte reicht.
#   Klonen + Hub-Abbild   Frischer Klon von BRANCH, Docker-Build.
#   Web-Fassung           expo export, atomar nach web_root getauscht.
#   App-Abhängigkeiten    Ein Abbild mit node_modules, gecacht über den
#                         Hash von package-lock.json.
#   App-Builds            Nur mit HOMEPILOT_IOS_BUILD=1; EAS baut, Apple
#                         bekommt ihn direkt.
#
# Zwei Regeln fürs Ändern: shellcheck muss sauber bleiben (läuft in der
# CI), und wer einen Schritt anfasst, testet ihn über den Update-Knopf
# zweimal – wegen der Selbst-Auffrischung zählt erst der zweite Lauf.
#
# ── Optional: auch den letzten Klick automatisieren ─────────────────────
#
# Dieses Skript startet den Container absichtlich nicht selbst - deine
# Tokens (HOMEPILOT_TOKEN, TOKEN_STEFAN, SUPABASE_SERVICE_KEY, ...) liegen
# ausschliesslich in Portainers Stack-Konfiguration, und das soll auch so
# bleiben, statt sie zusätzlich in eine Datei auf der Platte zu duplizieren.
#
# Wer trotzdem einen einzigen Befehl will: In Portainer unter Stacks →
# homepilot → "Webhook" einen Stack-Webhook aktivieren (löst bei einem
# POST-Aufruf automatisch "Update the stack" aus, ohne dass Portainer
# dafür Tokens preisgibt) und die angezeigte URL in
# github-credentials.env eintragen:
#
#   PORTAINER_WEBHOOK_URL=https://portainer.example.com/api/stacks/webhooks/xxxxxxxx
#
# Laeuft Portainer auf Port 9443 mit seinem selbst ausgestellten
# Zertifikat, kommt eine Zeile dazu - sonst bricht curl mit einem
# Zertifikatsfehler ab, mitten im sonst fertigen Update:
#
#   PORTAINER_INSECURE=1
#
# Ist die Variable gesetzt, ruft dieses Skript sie am Ende automatisch auf.
#
# ── Optional: die Web-Fassung der App gleich mit ──────────────────────
#
# Existiert der Zielordner der Web-Fassung (siehe docs/app-ohne-vpn.md)
# schon, baut dieses Skript sie bei jedem Lauf gleich mit - in einem
# Wegwerf-Container, ohne dass Node auf dem Host installiert sein muss.
# Ein eigener Ordner dafür ist der einzige Schalter; ohne ihn passiert
# hier nichts Neues.

set -euo pipefail

# Welcher Stand ins Haus geht.
#
# Der Name stand hier lange als Arbeitszweig und wurde beim Weiterziehen
# nicht mitgeführt - der Knopf baute dann beharrlich das Falsche, und von
# aussen sah es aus, als käme die Änderung nicht an. Deshalb ein fester
# Zweig als Vorgabe; wer etwas anderes bauen will, setzt HOMEPILOT_BRANCH
# in /opt/homepilot/github-credentials.env.
#
# Seit dem Zusammenführen aller Arbeitszweige ist das `main`. Vorher
# stand hier einer der `claude/…`-Zweige, und das war dieselbe Falle in
# klein: Ein Arbeitszweig heisst nach der Arbeit, die einmal darauf lag.
# Ist sie erledigt, zieht die nächste woanders hin - und der Knopf baut
# weiter den alten Namen. `main` heisst nach nichts und bleibt deshalb
# richtig.
BRANCH="${HOMEPILOT_BRANCH:-main}"
REPO="stibe881/Homepilot-Pro-neu"
WORKDIR="/tmp/homepilot-build"
CREDENTIALS_FILE="/opt/homepilot/github-credentials.env"
CONTAINER="homepilot-hub"
IMAGE="homepilot-hub"
WEB_ROOT="${HOMEPILOT_WEB_ROOT:-/opt/homepilot/web}"

if [ -f "$CREDENTIALS_FILE" ]; then
  # shellcheck disable=SC1090
  . "$CREDENTIALS_FILE"
fi
# Noch einmal, jetzt wo die Zugangsdatei gelesen ist. Oben stand
# BRANCH schon einmal - aber aus der blossen Umgebung, und der Kommentar
# dort verspricht, dass HOMEPILOT_BRANCH *in dieser Datei* den Zweig
# umstellt. Über den Update-Knopf stimmte das zufällig (systemd lädt
# dieselbe Datei als EnvironmentFile), von Hand aufgerufen nicht: Dann
# baute das Skript main, während der Update-Dienst gegen den
# eingetragenen Zweig verglich - und die Liste zeigte den ganzen
# Unterschied zwischen beiden als «kommt noch».
BRANCH="${HOMEPILOT_BRANCH:-main}"
# Wagenrücklauf am Zeilenende wegschneiden. Wer die Datei einmal unter
# Windows bearbeitet hat, hat CRLF drin – dann ist der Wert nicht "1",
# sondern "1\r", der Vergleich weiter unten schlägt fehl und die Prüfung
# des Zertifikats bleibt an, ohne dass man sähe warum. Dasselbe bei der
# Adresse: ein angehängtes \r macht aus ihr eine, die es nicht gibt.
PORTAINER_INSECURE="${PORTAINER_INSECURE:-0}"
PORTAINER_INSECURE="${PORTAINER_INSECURE%$'\r'}"
PORTAINER_WEBHOOK_URL="${PORTAINER_WEBHOOK_URL:-}"
PORTAINER_WEBHOOK_URL="${PORTAINER_WEBHOOK_URL%$'\r'}"
GITHUB_USER="${GITHUB_USER:-}"; GITHUB_USER="${GITHUB_USER%$'\r'}"
GITHUB_TOKEN="${GITHUB_TOKEN:-}"; GITHUB_TOKEN="${GITHUB_TOKEN%$'\r'}"
: "${GITHUB_USER:?GITHUB_USER fehlt – siehe Kopf dieses Skripts}"
: "${GITHUB_TOKEN:?GITHUB_TOKEN fehlt – siehe Kopf dieses Skripts}"

# ── Platzmessung ───────────────────────────────────────────────────────
#
# Nach jedem Update war weniger Platz da, und wir haben mehrfach geraten
# statt gemessen. Das hier schreibt vor und nach jedem Lauf mit, wieviel
# frei ist und was Docker belegt - nach zwei Läufen steht in der Datei,
# was wirklich wächst, statt einer Vermutung.
#
# Bewusst kein "du" über /var/lib/docker: Auf einer gewachsenen
# Installation läuft das minutenlang und würde jedes Update ausbremsen.
# "docker system df" beantwortet dieselbe Frage in einer Sekunde. Bleibt
# Docker flach und der freie Platz sinkt trotzdem, liegt es ausserhalb -
# dann sagt das die Zeile mit /opt und /var/log.
PLATZ_LOG="/opt/homepilot/platz.log"

# Wo Docker seine Daten hält. Nicht fest verdrahten: Auf einer
# Snap-Installation liegt alles unter /var/snap/docker/common/…, und
# /var/lib/docker ist ein fast leerer Rest. Wer dort nachsieht, misst am
# eigentlichen Verbrauch vorbei - genau das ist mir passiert.
docker_root() {
  docker info --format '{{.DockerRootDir}}' 2>/dev/null || echo /var/lib/docker
}

platz_frei_kb() { df --output=avail -k / | tail -1 | tr -d ' '; }

# Ausgabe fremder Werkzeuge kenntlich machen.
#
# Der Update-Dienst liest jede Zeile dieses Skripts mit und nimmt «⚠ …»
# als Warnung des Laufs, «✗ …» als Abbruch. Durch dieselbe Ausgabe laufen
# aber auch die Werkzeuge, die hier aufgerufen werden - und `eas build`
# schreibt eigene Warnzeichen. «Detected that your app uses Expo Go for
# development» stand danach in der App als Hinweis zum letzten Update,
# obwohl der Satz mit dem Update nichts zu tun hat.
#
# Der senkrechte Strich nimmt jeder fremden Zeile diese Bedeutung, und
# man sieht ihr an, dass sie von woanders kommt. `sed -u` gibt sie sofort
# weiter statt blockweise - sonst stünde der Fortschritt minutenlang.
# ── Wie lange jeder Schritt dauert (Punkt 770) ─────────────────────────
#
# «Das Update dauert lange» liess sich bisher nicht aufschlüsseln: Im
# Protokoll standen die Schritte, aber keine Zeiten. Jetzt merkt sich das
# Skript nach jedem grossen Schritt, was er gekostet hat, und zeigt die
# Liste am Ende - bevor jemand rät, welcher Teil zu beschleunigen wäre.
ZEITEN=""
ZEIT_MARKE=$SECONDS
zeit_merken() {
  ZEITEN="${ZEITEN}$(printf '  %4d s  %s' "$((SECONDS - ZEIT_MARKE))" "$1")"$'\n'
  ZEIT_MARKE=$SECONDS
}
zeiten_zeigen() {
  echo "→ Dauer der Schritte:"
  printf '%s' "$ZEITEN"
  printf '  %4d s  insgesamt bis hierher\n' "$SECONDS"
}

fremde_ausgabe() { sed -u 's/^/| /'; }

platz_notiz() {
  # $1 = "vorher" | "nachher"
  {
    echo "── $1  $(date '+%Y-%m-%d %H:%M:%S')"
    echo "   frei: $(numfmt --to=iec --from-unit=1024 "$(platz_frei_kb)")"
    docker system df 2>/dev/null | tail -n +2 | sed 's/^/   /'
    du -sxh /opt/homepilot /var/log "$(docker_root)" 2>/dev/null | sed 's/^/   /'
  } >> "$PLATZ_LOG" 2>/dev/null || true
}

FREI_VORHER=$(platz_frei_kb)
platz_notiz vorher

# Vorabprüfung: Antwortet Portainer überhaupt, und stolpert curl über
# das Zertifikat? Das kostet eine Sekunde und erspart die Enttäuschung,
# nach fünf Minuten Bauzeit am letzten Schritt zu scheitern. Bewusst nur
# eine Warnung: Das Abbild zu bauen lohnt sich auch dann, denn ausrollen
# lässt es sich danach von Hand.
#
# Bewusst GET auf /api/status und nicht der Webhook selbst - ein POST
# dorthin würde genau das Ausrollen auslösen, das hier erst geprüft wird.
if [ -n "${PORTAINER_WEBHOOK_URL:-}" ]; then
  PRE_INSECURE=""
  if [ "${PORTAINER_INSECURE:-0}" = "1" ]; then
    PRE_INSECURE="--insecure"
  fi
  PORTAINER_BASE="${PORTAINER_WEBHOOK_URL%%/api/*}"
  # shellcheck disable=SC2086
  curl -fsS $PRE_INSECURE -o /dev/null --max-time 10 "$PORTAINER_BASE/api/status" \
    2>/dev/null || PRE_CODE=$?
  case "${PRE_CODE:-0}" in
    0|22) ;;   # 22 = Portainer antwortet, mag nur diese Adresse nicht
    60|35|51)
      echo "⚠ Portainer: Zertifikatsfehler (curl-Code ${PRE_CODE})."
      echo "  Es stellt sein Zertifikat auf 9443 selbst aus. In"
      echo "  $CREDENTIALS_FILE gehört die Zeile:"
      echo "    PORTAINER_INSECURE=1"
      echo "  Ohne sie wird das Ausrollen am Ende scheitern - gebaut wird"
      echo "  trotzdem, ausrollen geht dann von Hand in Portainer."
      ;;
    7|28)
      echo "⚠ Portainer ist nicht erreichbar (curl-Code ${PRE_CODE})."
      echo "  Läuft der Container?  docker ps --filter name=portainer"
      ;;
  esac
fi

# Der alte Container läuft absichtlich weiter, während gebaut wird: Das
# neue Abbild entsteht daneben, unter demselben Namen. Erst ganz am Ende,
# unmittelbar vor dem Neuausrollen, wird gewechselt - so ist der Hub
# Sekunden weg statt Minuten. Und geht der Bau schief, läuft der alte
# Stand einfach weiter, statt dass das Haus ohne Steuerung dasteht.

echo "→ Hole den neuesten Code von ${REPO}@${BRANCH} …"
# Reste eines abgebrochenen Laufs zuerst weg. Aufgeräumt wird sonst erst
# ganz am Ende - bricht ein Lauf vorher ab (Portainer weg, Bau
# fehlgeschlagen), bleibt der Ordner liegen, und der nächste `git clone`
# scheitert an «destination path already exists». Mit `set -e` stirbt das
# Skript dann sofort, und der Update-Knopf tut scheinbar grundlos nichts.
rm -rf "$WORKDIR"
# --depth 50 statt 1: Aus der jüngeren Geschichte entsteht die
# «Was ist neu»-Liste in der App (Commit-Betreffzeilen seit dem Stand,
# der gerade läuft). Fünfzig reichen für jede realistische Update-Lücke.
git clone --depth 50 -b "$BRANCH" \
  "https://${GITHUB_USER}:${GITHUB_TOKEN}@github.com/${REPO}.git" "$WORKDIR"

# Der Stand, wie er auf GitHub steht - vor allen örtlichen
# Zusammenführungen. Er ist der einzige Commit dieses Baus, den GitHub
# kennt, und deshalb der einzige, von dem aus sich «was ist seither dazu
# gekommen?» überhaupt beantworten lässt.
#
# Ohne ihn stand im Bestätigungs-Dialog der App immer «die jüngsten
# Änderungen (der laufende Stand liess sich nicht genau vergleichen)» -
# eine Liste, die dasselbe zeigt, ob die Änderungen schon laufen oder
# nicht. Aus dem Haus kam daraufhin dreimal dieselbe Frage: «Ich habe
# das Update gemacht, trotzdem steht noch das Alte.» Sie war nicht zu
# beantworten, weil die Auskunft, die sie beantwortet hätte, geraten war.
BASIS="$(git -C "$WORKDIR" rev-parse --short HEAD)"

# ── Die anderen Zweige mit hineinnehmen ────────────────────────────────
#
# Der Knopf baut genau einen Zweig (BRANCH). Wer nebenher auf einem
# zweiten arbeitet, drückt auf «Update» und findet seine Änderung nicht
# im Haus - von aussen sieht das aus, als wäre sie nie gebaut worden.
# Genau das ist passiert.
#
# Deshalb wandern hier alle anderen Zweige des Repos in den Bau. Nur
# lokal: Nichts davon wird nach GitHub zurückgeschrieben, der Zweig auf
# GitHub bleibt, wie er ist.
#
# Was dabei schiefgehen kann, geht einzeln schief: Ein Zweig, der sich
# nicht ohne Konflikt hineinnehmen lässt, bleibt draussen und wird
# gemeldet - der Rest wird trotzdem gebaut. Sonst stünde das Haus wegen
# eines halbfertigen Versuchs ohne Update da.
#
# Abschalten: HOMEPILOT_MERGE_ALL=0 in /opt/homepilot/github-credentials.env.
# Dann baut der Knopf wieder ausschliesslich BRANCH.
MERGE_ALL="${HOMEPILOT_MERGE_ALL:-1}"
ZUSAETZLICH=""
AUSGELASSEN=""
if [ "$MERGE_ALL" = "1" ]; then
  # Zwei Dinge fehlen dem Klon von oben: Er ist flach (--depth 50), und
  # `clone -b … --depth` holt *nur* diesen einen Zweig - die anderen
  # kennt er gar nicht. Beides hier nachholen; ohne die Zeile mit der
  # Refspec fände die Schleife unten nie etwas.
  git -C "$WORKDIR" config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'
  if git -C "$WORKDIR" fetch --quiet --unshallow origin 2>/dev/null \
     || git -C "$WORKDIR" fetch --quiet origin 2>/dev/null; then
    for ZWEIG in $(git -C "$WORKDIR" for-each-ref --format='%(refname:short)' \
                     refs/remotes/origin \
                   | grep -v -e '^origin/HEAD$' -e "^origin/${BRANCH}\$"); do
      KURZ="${ZWEIG#origin/}"
      # Schon enthalten? Dann gibt es nichts zu tun und nichts zu melden.
      if git -C "$WORKDIR" merge-base --is-ancestor "$ZWEIG" HEAD 2>/dev/null; then
        continue
      fi
      # -c user.*: Ein Zusammenführen erzeugt einen Commit, und ohne
      # Namen bricht git ab. Der Name sagt, woher der Commit stammt.
      if git -C "$WORKDIR" \
           -c user.name='HomePilot Update' \
           -c user.email='update@homepilot.local' \
           merge --no-edit --no-ff "$ZWEIG" >/dev/null 2>&1; then
        ZUSAETZLICH="$ZUSAETZLICH $KURZ"
      else
        git -C "$WORKDIR" merge --abort >/dev/null 2>&1 || true
        AUSGELASSEN="$AUSGELASSEN $KURZ"
      fi
    done
  else
    echo "⚠ Die übrigen Zweige liessen sich nicht holen - gebaut wird nur ${BRANCH}."
  fi
  if [ -n "$ZUSAETZLICH" ]; then
    echo "→ Zusätzlich hineingenommen:$ZUSAETZLICH"
  fi
  if [ -n "$AUSGELASSEN" ]; then
    echo "⚠ Nicht hineingenommen (Konflikt mit ${BRANCH}):$AUSGELASSEN"
    echo "  Diese Zweige gehören auf GitHub zusammengeführt - von hier aus"
    echo "  liesse sich das nur raten."
  fi
fi

# Sich selbst auffrischen - gilt ab dem NÄCHSTEN Lauf. mv ersetzt die Datei
# atomar über einen neuen Inode; die gerade laufende Instanz liest ungestört
# aus der alten weiter. Damit entfällt das ewige Von-Hand-Kopieren nach
# jeder Skript-Änderung.
if ! cmp -s "$WORKDIR/deploy/rebuild-hub.sh" "$0"; then
  cp "$WORKDIR/deploy/rebuild-hub.sh" "$0.neu"
  chmod +x "$0.neu"
  mv "$0.neu" "$0"
  echo "→ Skript selbst aktualisiert - der neue Stand gilt ab dem nächsten Lauf."
fi
# Den Update-Dienst hier nur hinlegen, nie sofort neu starten: Ein
# Neustart würde genau den Bau abwürgen, den er gerade beaufsichtigt (er
# ist dessen Elternprozess). Der Neustart wird stattdessen für gleich
# nach diesem Lauf vorgemerkt - siehe dienst_neustart_planen unten.
#
# Bis hierher stand an dieser Stelle «danach einmal von Hand». Genau das
# blieb verlässlich liegen, und der Dienst lief monatelang mit einer
# Fassung, die neuere Knöpfe der App nicht kennt - ohne dass irgendwo
# stand, dass er der Grund ist.
LISTENER_ERNEUERT=0
if [ -f /opt/homepilot/update-listener.py ] \
   && ! cmp -s "$WORKDIR/deploy/update-listener.py" /opt/homepilot/update-listener.py; then
  if cp "$WORKDIR/deploy/update-listener.py" /opt/homepilot/update-listener.py; then
    LISTENER_ERNEUERT=1
    echo "→ update-listener.py aktualisiert - der Dienst startet gleich nach"
    echo "  diesem Lauf von selbst neu."
  else
    echo "⚠ update-listener.py liess sich nicht nach /opt/homepilot kopieren."
    echo "  Der Update-Dienst bleibt damit auf seinem alten Stand."
  fi
elif [ ! -f /opt/homepilot/update-listener.py ]; then
  # Ohne diese Zeile bliebe es still: Liegt der Dienst woanders, greift
  # die Auffrischung oben nie - und niemand erfährt davon.
  echo "⚠ /opt/homepilot/update-listener.py gibt es nicht - der Update-Dienst"
  echo "  liegt offenbar anderswo und frischt sich hier nicht mit auf."
  echo "  Wo er wirklich liegt, sagt: systemctl show -p ExecStart homepilot-update"
fi

# Der Neustart, sobald dieser Lauf vorbei ist. systemd-run legt dafür eine
# eigene, kurzlebige Einheit an - die hängt nicht am Dienst, den sie neu
# startet, und überlebt deshalb dessen Neustart. Ein «systemctl restart»
# von hier aus würde sich selbst (und diesen Bau) mitnehmen.
dienst_neustart_planen() {
  [ "$LISTENER_ERNEUERT" = "1" ] || return 0
  if ! command -v systemd-run >/dev/null 2>&1; then
    echo "⚠ systemd-run fehlt - den Update-Dienst bitte von Hand neu starten:"
    echo "  sudo systemctl restart homepilot-update"
    return 0
  fi
  # 20 Sekunden: genug, damit der Dienst die letzten Zeilen dieses Laufs
  # noch liest und der App «fertig» meldet, bevor er sich neu startet.
  if systemd-run --collect --on-active=20 \
      systemctl restart homepilot-update >/dev/null 2>&1; then
    echo "→ Der Update-Dienst startet in 20 Sekunden mit dem neuen Stand neu."
  else
    echo "⚠ Der Neustart des Update-Dienstes liess sich nicht vormerken."
    echo "  Bitte von Hand: sudo systemctl restart homepilot-update"
  fi
}
# Über die EXIT-Falle, damit der Neustart auch dann kommt, wenn der Lauf
# vorzeitig endet - gerade dann ist der neue Dienst wichtig.
trap dienst_neustart_planen EXIT

# Schon hier bestimmen, nicht erst beim Abbild: Der Stempel wandert auch
# in die Web-Fassung (version.json), damit die App prüfen kann, ob das
# Bundle im Browser zum laufenden Hub passt.
COMMIT="$(git -C "$WORKDIR" rev-parse --short HEAD)"
# Ausdrücklich hinschreiben, woraus gebaut wird. Zeigt HOMEPILOT_BRANCH
# auf etwas anderes als erwartet, baut der Knopf beharrlich den falschen
# Stand - und das sieht von aussen aus wie «die Änderung kam nicht an».
zeit_merken "Code holen und Zweige zusammenführen"
echo "→ Gebaut wird ${BRANCH} @ ${COMMIT} ($(git -C "$WORKDIR" log -1 --format='%s'))"
if [ -n "$ZUSAETZLICH" ]; then
  # Der Stempel steht auf GitHub nirgends - er gehört zur örtlichen
  # Zusammenführung. Ohne diese Zeile sucht man ihn dort vergeblich.
  echo "  (samt$ZUSAETZLICH - der Stand entsteht erst hier beim Bauen)"
fi

# Läuft dieser Stand schon? Dann trotzdem bauen (ein Neubau schadet nie),
# aber es dazusagen: Ein «Update» ohne neuen Commit sieht sonst nach
# einem Fehler aus - und bei unverändertem Git-Stand rollt Portainer je
# nach Version gar nicht erst neu aus.
RUNNING_COMMIT=$(docker exec "$CONTAINER" printenv HOMEPILOT_COMMIT 2>/dev/null || echo "")
if [ -n "$RUNNING_COMMIT" ] && [ "$RUNNING_COMMIT" = "$COMMIT" ]; then
  if [ "${HOMEPILOT_IOS_BUILD:-0}" = "1" ]; then
    echo "→ Der Hub läuft bereits mit Stand $COMMIT - dieser Lauf gilt vor"
    echo "  allem den App-Builds (iOS und Android)."
  else
    echo "⚠ Der Hub läuft bereits mit Stand $COMMIT - auf GitHub liegt nichts"
    echo "  Neueres. Gebaut wird trotzdem; wechselt Portainer den Container"
    echo "  nicht, ist das hier der Grund und kein Fehler."
  fi
fi

# «Was ist neu»: die Betreffzeilen seit dem laufenden Stand wandern als
# changes.txt ins Abbild - die App zeigt sie nach dem Update einmal an.
# Kennt die (flache) Geschichte den alten Stand nicht, eben die letzten
# zehn; besser eine grosszügige Liste als gar keine.
# --no-merges: «Merge remote-tracking branch …» ist Buchhaltung des
# Zweige-Abgleichs (deploy/zweige.py), keine Änderung - in den Release
# Notes sagt so eine Zeile niemandem etwas.
#
# Gerechnet wird von der *Basis* des laufenden Abbilds, nicht von seinem
# Commit. Der Commit entsteht erst hier beim Bauen aus mehreren Zweigen,
# lebt nur im WORKDIR dieses Laufs - und der wird weggeräumt. Der frische
# Klon kennt ihn also nie, `cat-file -e` scheiterte planmässig, und es
# griff jedes Mal der Ersatz: die zehn neusten Betreffzeilen, ob sie
# laufen oder nicht. Genau die Liste, über die sich das Haus beschwert
# hat - hier sogar ohne jeden Vorbehalt, denn «Was dieses Update
# mitbrachte» kennt kein «ungefähr».
#
# Die Basis dagegen kommt von GitHub und steckt im Klon.
CHANGES_FILE="$WORKDIR/hub/homepilot/changes.txt"
RUNNING_BASE=$(docker exec "$CONTAINER" printenv HOMEPILOT_BASE_COMMIT 2>/dev/null || echo "")
RUNNING_BASE="${RUNNING_BASE%$'\r'}"
for VON in "$RUNNING_BASE" "$RUNNING_COMMIT"; do
  [ -n "$VON" ] && [ "$VON" != "unbekannt" ] || continue
  git -C "$WORKDIR" cat-file -e "$VON^{commit}" 2>/dev/null || continue
  git -C "$WORKDIR" log --no-merges --format='%s' "$VON..HEAD" > "$CHANGES_FILE" 2>/dev/null || true
  break
done
# Kein Ersatz aus den zehn neusten mehr. Lässt sich der laufende Stand
# nicht auflösen, bleibt die Liste leer - die App sagt dann «keine
# Liste», und das ist wahr. Zehn geratene Zeilen sahen dagegen aus wie
# eine Auskunft.
if [ ! -f "$CHANGES_FILE" ]; then
  : > "$CHANGES_FILE"
fi

# ── Das Abbild mit den App-Abhängigkeiten ──────────────────────────────
#
# Web-Fassung und iOS-Build brauchen beide ein `npm ci` im Ordner app/.
# Beides lief früher über `docker run -v "$WORKDIR/app:/app"` - und genau
# daran scheiterte es auf einem Docker aus dem Snap: Der Dienst sieht ein
# eigenes /tmp, der Ordner kam im Container leer an, und `npm ci` brach
# nach Sekunden ab. Sichtbar war davon nur «liess sich nicht anstossen».
#
# `docker build` hat dieses Problem nicht: Den Bau-Kontext packt der
# Client und schickt ihn an den Dienst - kein Pfad, den der Dienst selbst
# finden müsste. Deshalb wandert die Installation hierher, und beide
# Schritte laufen anschliessend in einem Abbild statt auf einer
# eingehängten Ablage.
#
# node:20-bookworm-slim statt alpine: Metro/Expo bringen gelegentlich
# Pakete mit, die eine echte glibc statt musl erwarten.
# ── Die Build-Nummer für Apple ─────────────────────────────────────────
#
# Apple nimmt jede Build-Nummer genau einmal an. EAS' `autoIncrement`
# zählt sie in der app.json hoch - und schreibt sie damit in eine Datei,
# die hier aus einem frischen Klon stammt und nach dem Lauf weggeworfen
# wird. Die Erhöhung überlebte den Lauf nicht: Jeder Build war wieder
# Nummer 2, und Apple wies ihn ab, weil es die 2 schon hatte.
#
# Früher stand hier die Anzahl Commits (git rev-list --count HEAD).
# Aus dem flachen Klon oben (--depth 50) ist die aber keine feste
# Grösse: Wie viele Commits die 50 Schritte erreichen, hängt von der
# Verzweigungs-Topologie ab - und die ändert sich mit jeder
# Zusammenführung. So folgte auf Build 928 ein Build 168, und TestFlight
# bot ihn nie an, denn eine kleinere Nummer ist kein Update.
#
# Die Minuten seit 1970 können nur wachsen, ganz gleich, was mit der
# Geschichte passiert, und bleiben noch Jahrzehnte unter Apples
# Obergrenze (2^31). Dass zwei Builds in derselben Minute kollidieren,
# verhindert schon die Bauzeit.
#
# Bewusst mit sed statt mit node: Auf dem Host muss kein Node liegen -
# dafür gibt es das Abbild unten. Gesetzt wird aber, bevor das Abbild
# gebaut wird, denn es nimmt die app.json mit hinein.
BUILD_NUMMER="$(( $(date +%s) / 60 ))"
# Und derselbe Griff für den Stand (Punkt 545). Die App wusste bisher
# nur, *wann* ihre Fassung gebaut wurde, nicht *woraus* - und genau das
# ist die Frage, wenn eine Änderung fehlt. Der Hub sagt seinen Commit
# seit je (System → Überblick), die Web-Fassung schreibt ihn in die
# version.json; die App war die Lücke dazwischen.
#
# Der Wert steht in der app.json und wandert damit in beides: in den
# iOS-Build (das Abbild nimmt die Datei mit hinein) und in die
# OTA-Fassung (eas update legt die Konfiguration in sein Manifest).
# Jede Fassung trägt so den Stand, aus dem sie wirklich entstand.
sed -i -E \
  -e "s/(\"buildNumber\"[[:space:]]*:[[:space:]]*\")[0-9]+(\")/\1${BUILD_NUMMER}\2/" \
  -e "s/(\"versionCode\"[[:space:]]*:[[:space:]]*)[0-9]+/\1${BUILD_NUMMER}/" \
  -e "s/(\"commit\"[[:space:]]*:[[:space:]]*\")[^\"]*(\")/\1${COMMIT}\2/" \
  "$WORKDIR/app/app.json"
echo "→ Build-Nummer für Apple und Google Play: ${BUILD_NUMMER}"
echo "→ Stand in der App-Konfiguration: ${COMMIT}"

# Die Firebase-Zugangsdatei für Android-Push (docs/android.md). Sie steht
# in der .gitignore und fehlt deshalb in jedem frischen Klon - liegt sie
# auf dem Host, wandert sie hier in den Bau-Kontext, BEVOR das
# App-Abbild entsteht. Ohne sie baut die App trotzdem, nur Push bleibt
# auf Android stumm.
if [ -f /opt/homepilot/google-services.json ]; then
  cp /opt/homepilot/google-services.json "$WORKDIR/app/google-services.json"
  echo "→ google-services.json vom Host übernommen (Android-Push)."
fi

DEPS_IMAGE="homepilot-appdeps"
WEB_IMAGE="homepilot-webdist"
DEPS_GEBAUT=0

app_abbild() {
  # Nur einmal je Lauf, auch wenn Web-Fassung und iOS-Build beide fragen.
  if [ "$DEPS_GEBAUT" = "1" ]; then
    return 0
  fi
  echo "→ Installiere die App-Abhängigkeiten (einmal für Web und iOS) …"
  if docker build -t "$DEPS_IMAGE" -f - "$WORKDIR/app" <<'DOCKERFILE'
FROM node:20-bookworm-slim
WORKDIR /app
# Erst nur die beiden Paketdateien, dann installieren, dann der Rest
# (Punkt 770). Vorher stand hier «COPY . .» vor «npm ci»: Jede geänderte
# Zeile der App - und die app.json ändert sich in jedem Lauf, das Skript
# schreibt Build-Nummer und Commit hinein - liess Docker sämtliche
# Abhängigkeiten neu installieren. So geschieht das nur noch, wenn sich
# die Sperrdatei ändert.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# EAS bestimmt sonst über Git, welche Dateien es hochlädt. Hier gibt es
# kein Git (der Ordner ist aus dem Abbild, nicht aus einer Arbeitskopie),
# deshalb läuft der Build mit EAS_NO_VCS=1 - und dann ist diese Liste das
# Einzige, was node_modules vom Upload fernhält. Ohne sie wandern
# hunderte Megabyte zu Expo, die dort ohnehin neu installiert werden.
RUN printf 'node_modules/\ndist/\n.expo/\n.git/\n' > .easignore
DOCKERFILE
  then
    DEPS_GEBAUT=1
    zeit_merken "App-Abhängigkeiten (npm ci)"
    return 0
  fi
  echo "⚠ 'npm ci' ist fehlgeschlagen - ohne die Abhängigkeiten lassen sich"
  echo "  weder die Web-Fassung noch der iOS-Build erzeugen. Die Ausgabe"
  echo "  darüber nennt die Ursache."
  echo "  Häufigster Fall: 'Missing … from lock file'. Dann steht ein Paket"
  echo "  in app/package.json, aber nicht in app/package-lock.json - 'npm"
  echo "  ci' baut bewusst nur nach der Sperrdatei. Zu beheben im Repo,"
  echo "  nicht hier: im Ordner app/ einmal"
  echo "    npm install --package-lock-only"
  echo "  laufen lassen und die geänderte package-lock.json einchecken."
  return 1
}

# ── OTA-Fassung für die Telefone ───────────────────────────────────────
#
# Hinter app_abbild(), und das ist keine Kosmetik: Der Block stand
# lange weiter oben - vor der Funktion und vor $DEPS_IMAGE. In der
# Bash gibt es keine Vorwärtsdeklaration, also lief hier jedes Mal
# «app_abbild: command not found», und die Veröffentlichung schlug
# stumm fehl. Vier Tage lang bekam kein Telefon mehr eine Fassung.
# Er stand ausserdem im Zweig «dieser Stand läuft schon», also lief
# er ausgerechnet dann nicht, wenn es etwas Neues zu liefern gab.
#
# Der Knopf tauschte bisher nur die Web-Fassung; die Telefone bekamen
# neuen Code erst mit dem nächsten TestFlight-Build. Das fiel erst auf,
# als ein Knopf «bei mir da, bei ihr nicht» war - beide Telefone hingen
# auf demselben alten Stand, und die gleiche Versionsnummer täuschte
# Aktualität vor: Sie ist die des Builds, nicht der nachgeladenen
# Fassung.
#
# Deshalb veröffentlicht jeder Lauf jetzt auch über EAS Update - sofern
# ein EXPO_TOKEN in der Zugangsdatei liegt. Erreicht werden nur Builds
# mit derselben runtimeVersion: Wer einen älteren Build installiert hat,
# braucht einmal TestFlight, danach greift OTA wieder.
#
# Die runtimeVersion hing dabei lange an der App-Version - und weil die
# bei jeder Auslieferung hochgezählt gehört, kappte jede Auslieferung
# genau diesen Kanal. Der Hub war neu, die Telefone nicht, und die
# hochgezählte Nummer täuschte Aktualität vor. Sie steht deshalb jetzt
# fest in app/app.json und ändert sich nur, wenn sich nativ etwas
# ändert (siehe CLAUDE.md, «Ausliefern»).
# Ein Fehlschlag hier lässt den Rest des Updates unberührt.
EXPO_TOKEN="${EXPO_TOKEN:-}"; EXPO_TOKEN="${EXPO_TOKEN%$'\r'}"
if [ -z "$EXPO_TOKEN" ]; then
  echo "→ Keine OTA-Fassung: EXPO_TOKEN fehlt in $CREDENTIALS_FILE."
  echo "  Die Telefone bleiben auf ihrem Stand, bis ein iOS-Build kommt."
else
  echo "→ Veröffentliche die OTA-Fassung für die Telefone (EAS Update) …"
  # Die Laufzeit gehört in die Meldung: Sie allein entscheidet, welche
  # Builds diese Fassung überhaupt annehmen. Am 29. August lagen auf dem
  # Kanal nur noch Fassungen einer alten Laufzeit (0.7.0), während die
  # Telefone längst auf 3 liefen - vier Tage lang bekam kein Gerät mehr
  # etwas, und niemand sah es.
  OTA_RUNTIME=$(python3 -c "import json; print(json.load(open('$WORKDIR/app/app.json'))['expo'].get('runtimeVersion', '?'))" 2>/dev/null || echo "?")
  # In eine Datei statt nur durch die Pipe: Beim Fehlschlag stand hier
  # bisher «Details: expo.dev» - der eigentliche Grund war weggeworfen,
  # und wer ihn suchte, fand ihn nirgends. Derselbe Griff wie beim
  # iOS-Build weiter unten.
  OTA_LOG=$(mktemp)
  if app_abbild && docker run --rm -e EXPO_TOKEN="$EXPO_TOKEN" \
      -e EAS_NO_VCS=1 \
      "$DEPS_IMAGE" \
      npx eas-cli@latest update --branch production \
        --message "Stand $COMMIT" --non-interactive 2>&1 |
      fremde_ausgabe | tee "$OTA_LOG"
    [ "${PIPESTATUS[0]}" = "0" ]; then
    echo "✓ OTA-Fassung veröffentlicht (Stand $COMMIT, Laufzeit $OTA_RUNTIME)."
    echo "  Die Telefone holen sie beim nächsten Öffnen der App -"
    echo "  angewendet wird sie beim übernächsten Start."
    # Die Kennung der eben veröffentlichten Gruppe festhalten (Punkt 231):
    # deploy/ota-zurueck.sh geht damit auf die vorletzte Fassung zurück und
    # erkennt Veröffentlichungen, die am Update-Knopf vorbeiliefen. Neben
    # den anderen Deploy-Artefakten (platz.log, Zugangsdatei) in
    # /opt/homepilot - der Bau-Ordner wird am Ende weggeworfen, dort wäre
    # die Notiz nach dem Lauf verloren. eas-cli druckt die Kennung als
    # Zeile «Update group ID  <uuid>»; das «| » stammt von fremde_ausgabe.
    OTA_GRUPPE=$(sed 's/^| //' "$OTA_LOG" | grep -iE 'update group id' \
      | grep -oiE '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' \
      | head -1 || true)
    OTA_VERLAUF="/opt/homepilot/ota-verlauf.log"
    if [ -n "$OTA_GRUPPE" ]; then
      echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $OTA_GRUPPE commit=$COMMIT runtime=$OTA_RUNTIME branch=production" \
        >> "$OTA_VERLAUF" 2>/dev/null || true
      # Nur die jüngsten 50 behalten - die Datei ist ein Gedächtnis für
      # den Rückweg, kein Archiv.
      if [ -f "$OTA_VERLAUF" ] && [ "$(wc -l < "$OTA_VERLAUF")" -gt 50 ]; then
        tail -n 50 "$OTA_VERLAUF" > "$OTA_VERLAUF.neu" 2>/dev/null \
          && mv "$OTA_VERLAUF.neu" "$OTA_VERLAUF" || rm -f "$OTA_VERLAUF.neu"
      fi
      echo "  Gruppe $OTA_GRUPPE - zurück ginge es mit deploy/ota-zurueck.sh."
    else
      # Nur eine Notiz, kein Fehler: ota-zurueck.sh fragt die Gruppen
      # ohnehin bei EAS nach (eas update:list) - ihm fehlt dann bloss die
      # Gegenprobe gegen dieses Gedächtnis.
      echo "  (Keine Gruppen-Kennung in der eas-Ausgabe gefunden -"
      echo "  ota-zurueck.sh liest sie bei Bedarf über «eas update:list».)"
    fi
  else
    echo "⚠ OTA-Veröffentlichung fehlgeschlagen - Web-Fassung und Hub sind"
    echo "  davon unberührt. Die Telefone bleiben auf ihrem Stand, bis ein"
    echo "  iOS-Build kommt."
    # Die entscheidenden Zeilen gleich mitgeben, statt auf eine Webseite
    # zu verweisen: Wer das hier liest, sitzt vor dem Log und nicht vor
    # dem Browser. Das «| » stammt von fremde_ausgabe.
    sed 's/^| //' "$OTA_LOG" | grep -iE "error|failed|cannot|missing|denied|invalid|not found" \
      | tail -3 | sed 's/^/  /'
    echo "  Vollständig: expo.dev/accounts/stibe88 → Projekt homepilot."
  fi
  rm -f "$OTA_LOG"
fi

if [ -n "$WEB_ROOT" ] && [ "$WEB_ROOT" != "/" ] && [ ! -d "$WEB_ROOT" ]; then
  # Bisher wurde hier stumm übersprungen - und niemand erfuhr, warum die
  # Web-Fassung nie neuer wurde.
  echo "⚠ Web-Ordner $WEB_ROOT fehlt - die Web-Fassung wird nicht gebaut."
  echo "  Anlegen mit: sudo mkdir -p $WEB_ROOT"
fi
zeit_merken "OTA-Fassung für die Telefone"
if [ -n "$WEB_ROOT" ] && [ "$WEB_ROOT" != "/" ] && [ -d "$WEB_ROOT" ]; then
  echo "→ Baue die Web-Fassung der App …"
  # Eine Schicht auf dem Abhängigkeits-Abbild; das fertige dist/ holt
  # danach `docker cp` heraus - auch das über die Schnittstelle, ohne
  # einen Pfad, den der Docker-Dienst selbst finden müsste.
  if app_abbild && docker build -t "$WEB_IMAGE" - <<DOCKERFILE
FROM ${DEPS_IMAGE}
RUN npm run build:web
DOCKERFILE
  then
    # Erst danebenlegen, dann tauschen. Der Live-Ordner wird nur geleert,
    # wenn eine vollständige neue Fassung bereitliegt - sonst stünde bei
    # einem Abbruch mitten im Kopieren gar keine App mehr da, und der Hub
    # liefert ohne index.html beim nächsten Start nur noch die
    # Schnittstelle aus.
    STAGING="${WEB_ROOT%/}.neu"
    rm -rf "$STAGING"
    mkdir -p "$STAGING"
    HILFS_ID=$(docker create "$WEB_IMAGE")
    docker cp "$HILFS_ID:/app/dist/." "$STAGING/" || true
    docker rm -f "$HILFS_ID" >/dev/null 2>&1 || true
    if [ -f "$STAGING/index.html" ]; then
      # Der Stempel, mit dem die App prüft, ob ihr Bundle zum Hub passt.
      printf '{"commit":"%s"}\n' "$COMMIT" > "$STAGING/version.json"
      # Den Ordner selbst behalten, nur seinen Inhalt tauschen: Er ist in
      # den Container eingehängt, ein neuer Ordner wäre dort unsichtbar.
      find "$WEB_ROOT" -mindepth 1 -delete
      cp -r "$STAGING/." "$WEB_ROOT/"
      rm -rf "$STAGING"
      echo "✓ Web-Fassung aktualisiert (Stand $COMMIT)."
    else
      rm -rf "$STAGING"
      echo "⚠ Der Web-Bau lieferte keine index.html - die bisherige Fassung"
      echo "  bleibt online. Der Hub selbst wird trotzdem weitergebaut."
    fi
  else
    echo "⚠ Web-Bau fehlgeschlagen - die bisherige Fassung bleibt online."
    echo "  Der Hub selbst wird trotzdem weitergebaut."
  fi
fi

zeit_merken "Web-Fassung"

# Den laufenden Stand beiseitelegen, bevor der neue entsteht. Kommt der
# neue nicht hoch, wird diese Marke wieder zur Hauptmarke - ohne sie
# müsste man den alten Commit von Hand suchen und neu bauen.
PREV_IMAGE_ID=""
if PREV_IMAGE_ID=$(docker image inspect "$IMAGE" -f '{{.Id}}' 2>/dev/null); then
  docker tag "$PREV_IMAGE_ID" "$IMAGE:prev" >/dev/null 2>&1 || PREV_IMAGE_ID=""
fi

# Mit wiederverwendeten Schichten (Punkt 770). Gemeldet: «Es dauert sehr
# lange, wenn ich auf den Update-Knopf klicke.» Hier stand «--no-cache»,
# und damit installierte jeder Lauf ffmpeg, tesseract, einen Compiler und
# sämtliche Python-Pakete neu - für eine geänderte Zeile Code. Das
# Dockerfile ist jetzt so geschichtet, dass der Code zuletzt kommt: Ein
# neuer Commit baut zwingend die Code-Schicht neu, ein alter Stand kann
# also nicht im Abbild hängen bleiben. Die Pakete darunter entstehen
# einmal im Monat frisch (PAKETE_STAND), yt-dlp einmal am Tag.
#
# Der Notausgang: HOMEPILOT_NO_CACHE=1 in der Zugangsdatei baut einmal
# wieder alles von Grund auf - wenn ein Abbild sich seltsam benimmt und
# man die Schichten als Ursache ausschliessen will.
BAU_SCHALTER=""
if [ "${HOMEPILOT_NO_CACHE:-0}" = "1" ]; then
  BAU_SCHALTER="--no-cache"
  echo "→ Baue das Abbild neu (ohne Cache, HOMEPILOT_NO_CACHE=1) …"
else
  echo "→ Baue das Abbild neu (unveränderte Schichten bleiben) …"
fi
# Commit und Bauzeit wandern ins Abbild (COMMIT stammt von weiter oben).
# Ohne sie zeigt die App nur «läuft», und nach einem Update sieht man
# nicht, ob der Container wirklich der neue ist.
# shellcheck disable=SC2086
docker build $BAU_SCHALTER \
  --build-arg "PAKETE_STAND=$(date +%Y-%m)" \
  --build-arg "YTDLP_STAND=$(date +%F)" \
  --build-arg "GIT_COMMIT=$COMMIT" \
  --build-arg "GIT_BASE=$BASIS" \
  --build-arg "GIT_BRANCH=$BRANCH" \
  --build-arg "BUILD_TIME=$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  -t "$IMAGE" "$WORKDIR/hub"

# Das vorige Abbild verliert nur seine Markierung (dasselbe Tag zeigt
# jetzt aufs neue) und bleibt als "dangling" auf der Platte liegen. Der
# noch laufende Container hält sein Abbild weiter fest, das räumt Docker
# also nicht weg - ungenutzte Reste von zwei oder mehr Durchläufen zuvor
# aber schon. Ohne dieses Aufräumen füllt sich die Platte nach ein paar
# Updates von selbst, und dann schlägt nicht nur der nächste Bau fehl,
# sondern jedes Schreiben auf /config (Konfiguration speichern,
# Lautsprecher-Gruppen, Szenen …).
docker image prune -f >/dev/null
# Der zweite, grössere Fresser: BuildKits Bau-Zwischenspeicher - auf
# docker01 war ER der Hauptteil der vollen Platte (4.8 GB), als noch
# jeder Lauf ohne Cache baute und 450 MB Nutzloses dazulegte. Jetzt wird
# er gebraucht (Punkt 770): Er hält die Schichten mit den Paketen, die
# ein Update schnell machen - Hub und App zusammen gut 2 GB. Deshalb der
# Deckel bei 4 GB statt 2: Bei 2 warf das Aufräumen genau die Schichten
# weg, die der nächste Lauf wiederverwenden soll. Anders einstellen mit
# HOMEPILOT_BAU_CACHE (z. B. «6GB»); ältere Docker-Fassungen kennen
# --keep-storage nicht - dann eben alles weg, und der nächste Lauf ist
# wieder langsam.
docker builder prune -f --keep-storage "${HOMEPILOT_BAU_CACHE:-4GB}" >/dev/null 2>&1 \
  || docker builder prune -f >/dev/null 2>&1 || true
zeit_merken "Hub-Abbild"
echo "✓ Abbild '$IMAGE' ist aktuell, alte Schichten aufgeräumt."

# ── Optional: iOS-Build anstossen ───────────────────────────────────────
#
# Nur auf ausdrücklichen Wunsch (HOMEPILOT_IOS_BUILD=1, gesetzt vom
# Update-Knopf in der App, wenn man dort «mit iOS-Build» wählt). Ein
# App-Store-Build kostet Bauminuten im EAS-Kontingent und erzeugt eine
# neue TestFlight-Fassung - das soll kein Nebeneffekt jedes Updates sein.
#
# Gebaut wird auf den EAS-Servern; dieser Rechner stösst nur an. Dafür
# braucht es einen Zugriffs-Token (expo.dev → Account → Access tokens)
# in der Zugangsdatei:
#
#   EXPO_TOKEN=...
#
# --auto-submit reicht den fertigen Build gleich bei Apple ein;
# --no-wait beendet den Aufruf, sobald der Auftrag angenommen ist -
# sonst hielte er diesen Lauf 20 Minuten fest, für nichts.
if [ "${HOMEPILOT_IOS_BUILD:-0}" = "1" ]; then
  EXPO_TOKEN="${EXPO_TOKEN:-}"; EXPO_TOKEN="${EXPO_TOKEN%$'\r'}"
  if [ -z "$EXPO_TOKEN" ]; then
    echo "⚠ iOS-Build gewünscht, aber EXPO_TOKEN fehlt in $CREDENTIALS_FILE."
    echo "  Token erzeugen auf expo.dev → Account settings → Access tokens."
  else
    # Die App-Version bestimmt die runtimeVersion – und damit, welche
    # OTA-Fassungen auf diesen Build passen. Sie gehört ins Log: Ein
    # Build mit unveränderter Version nimmt auch alle alten OTA-Fassungen
    # an (Punkt 12 der Werkbank-Liste; Aufräumen: deploy/ota-aufraeumen.sh).
    APP_VERSION=$(python3 -c "import json; print(json.load(open('$WORKDIR/app/app.json'))['expo']['version'])" 2>/dev/null || echo "?")
    RUNTIME_VERSION=$(python3 -c "import json; print(json.load(open('$WORKDIR/app/app.json'))['expo'].get('runtimeVersion', '?'))" 2>/dev/null || echo "?")
    echo "→ Stosse den iOS-Build an (EAS baut, Apple bekommt ihn direkt) …"
    echo "  App-Version $APP_VERSION – bei einer Auslieferung mit Änderungen"
    echo "  gehört sie hochgezählt (app/app.json, siehe CLAUDE.md)."
    echo "  Laufzeit $RUNTIME_VERSION – nur diese entscheidet, welche"
    echo "  OTA-Fassungen auf diesen Build passen. Sie ändert sich nur bei"
    echo "  nativen Änderungen."
    # EXPO_NO_CAPABILITY_SYNC=1: EAS möchte die Fähigkeiten der Bundle-ID
    # im Apple-Portal selbst nachziehen. Für App-Gruppen schickt es dabei
    # eine Anfrage, die Apple zurückweist («Unexpected or invalid value at
    # data.relationships.bundleIdCapabilities») - und bricht den ganzen
    # Build ab, obwohl im Portal alles stimmt. Also gar nicht erst
    # versuchen: Die Fähigkeiten werden dort von Hand gesetzt, einmalig,
    # und danach ändern sie sich nicht mehr.
    IOS_LOG=$(mktemp)
    if app_abbild && docker run --rm -e EXPO_TOKEN="$EXPO_TOKEN" \
        -e EAS_NO_VCS=1 \
        -e EXPO_NO_CAPABILITY_SYNC=1 \
        "$DEPS_IMAGE" \
        npx eas-cli@latest build --platform ios --profile production \
          --auto-submit --non-interactive --no-wait 2>&1 |
        fremde_ausgabe | tee "$IOS_LOG"
      [ "${PIPESTATUS[0]}" = "0" ]; then
      echo "✓ iOS-Build läuft auf den EAS-Servern - TestFlight meldet sich."
    else
      echo "⚠ iOS-Build liess sich nicht anstossen - das Hub-Update selbst"
      echo "  ist davon unberührt."
      # Die entscheidende Zeile aus dem eas-Log gleich mitgeben: «liess
      # sich nicht anstossen» ohne das Warum hiess bisher, die Ursache
      # per SSH im Journal zu suchen. Das «| » stammt von fremde_ausgabe.
      sed 's/^| //' "$IOS_LOG" | grep -iE "error|failed|cannot|missing" \
        | tail -1 | cut -c1-90 | sed 's/^/  /'
      # Die häufigsten Gründe haben eine Lösung, die nicht im Log steht.
      # Wer das liest, soll wissen, wohin - nicht bloss, dass etwas
      # schiefging.
      if grep -qiE "application-groups|app group|bundleIdCapabilities" "$IOS_LOG"; then
        echo "  Es fehlt die App-Gruppe im Apple-Portal. Einmalig:"
        echo "  1. developer.apple.com → Identifiers → App Groups → +"
        echo "     Name frei, Kennung: group.me.stibe.homepilot"
        echo "  2. Bei ch.stibe.homepilot und ch.stibe.homepilot.widget"
        echo "     «App Groups» anhaken und die Gruppe auswählen."
      elif grep -qiE "credentials|provisioning|bundle identifier|not registered" "$IOS_LOG"; then
        # Ein neues Bau-Ziel (zuletzt: die Watch-App mit
        # ch.stibe.homepilot.watch) braucht erstmalig Kennung und Profil
        # bei Apple - im stillen Lauf legt EAS nichts Neues an.
        echo "  Vermutlich fehlen Apple-Unterlagen für ein neues Bau-Ziel."
        echo "  Einmalig einen Build mit Rückfragen anstossen:"
        echo "    sudo docker run --rm -it -e EXPO_TOKEN=<Token> \\"
        echo "      homepilot-appdeps npx eas-cli@latest build \\"
        echo "      --platform ios --profile production"
        echo "  Danach geht es wieder über den Update-Knopf."
      else
        echo "  Details: expo.dev/accounts/stibe88."
      fi
    fi
    rm -f "$IOS_LOG"
  fi
fi

# ── Optional: Android-Build anstossen ───────────────────────────────────
#
# Derselbe Knopf wie für iOS: «Hub + App-Builds» in der App setzt
# HOMEPILOT_IOS_BUILD=1, und seither gehört Android dazu - ein Haushalt
# mit beiden Telefonsorten will beide Fassungen im selben Zug. Wer eine
# Plattform einzeln will, überstimmt mit HOMEPILOT_ANDROID_BUILD=0
# (oder =1 ohne iOS) in /opt/homepilot/github-credentials.env.
#
# Gebaut wird das Profil «play» (eas.json): ein App-Bundle statt der
# APK des Produktionsprofils, denn die Play Console nimmt nur .aab an.
# --auto-submit reicht es dort ein (Spur «internal») - dafür muss
# einmalig ein Google-Dienstkonto-Schlüssel mit Play-Zugriff bei EAS
# liegen, und die allererste Fassung verlangt Google von Hand
# hochgeladen (beides: docs/android.md).
HOMEPILOT_ANDROID_BUILD="${HOMEPILOT_ANDROID_BUILD:-${HOMEPILOT_IOS_BUILD:-0}}"
if [ "${HOMEPILOT_ANDROID_BUILD}" = "1" ]; then
  EXPO_TOKEN="${EXPO_TOKEN:-}"; EXPO_TOKEN="${EXPO_TOKEN%$'\r'}"
  if [ -z "$EXPO_TOKEN" ]; then
    echo "⚠ Android-Build gewünscht, aber EXPO_TOKEN fehlt in $CREDENTIALS_FILE."
    echo "  Token erzeugen auf expo.dev → Account settings → Access tokens."
  else
    echo "→ Stosse den Android-Build an (EAS baut, Google Play bekommt ihn) …"
    ANDROID_LOG=$(mktemp)
    if app_abbild && docker run --rm -e EXPO_TOKEN="$EXPO_TOKEN" \
        -e EAS_NO_VCS=1 \
        "$DEPS_IMAGE" \
        npx eas-cli@latest build --platform android --profile play \
          --auto-submit --non-interactive --no-wait 2>&1 |
        fremde_ausgabe | tee "$ANDROID_LOG"
      [ "${PIPESTATUS[0]}" = "0" ]; then
      echo "✓ Android-Build läuft auf den EAS-Servern - er geht danach an"
      echo "  die Play Console (interne Testspur)."
      # Das Einreichen passiert erst nach dem Bauen und auf den
      # EAS-Servern - hier ist der Lauf da längst vorbei. Wer also grün
      # liest und trotzdem nichts in der Play Console findet, schaut auf
      # expo.dev unter «Submissions» nach; die häufigste Meldung dort
      # («The caller does not have permission») hat nichts mit dem Build
      # zu tun, sondern mit den Rechten des Dienstkontos.
      echo "  Ergebnis des Einreichens: expo.dev → Submissions"
      echo "  (scheitert es dort: docs/android.md, letzter Abschnitt)."
    else
      echo "⚠ Android-Build liess sich nicht anstossen - Hub-Update und"
      echo "  iOS-Build sind davon unberührt."
      sed 's/^| //' "$ANDROID_LOG" | grep -iE "error|failed|cannot|missing|denied" \
        | tail -1 | cut -c1-90 | sed 's/^/  /'
      # Die zwei einmaligen Stolpersteine haben Lösungen, die nicht im
      # Log stehen - wer hier liest, soll wissen, wohin.
      if grep -qiE "keystore|credentials" "$ANDROID_LOG"; then
        echo "  Vermutlich fehlt der Android-Signierschlüssel bei EAS."
        echo "  Einmalig einen Build mit Rückfragen anstossen - EAS legt"
        echo "  ihn dabei an und verwahrt ihn:"
        echo "    sudo docker run --rm -it -e EXPO_TOKEN=<Token> \\"
        echo "      homepilot-appdeps npx eas-cli@latest build \\"
        echo "      --platform android --profile play"
      elif grep -qiE "service account|serviceAccount|google play|submission" "$ANDROID_LOG"; then
        echo "  Vermutlich fehlt der Dienstkonto-Schlüssel fürs Einreichen."
        echo "  Einmalig: Play Console → API-Zugriff → Dienstkonto anlegen,"
        echo "  Schlüssel als JSON laden, dann hochladen mit:"
        echo "    sudo docker run --rm -it -e EXPO_TOKEN=<Token> \\"
        echo "      homepilot-appdeps npx eas-cli@latest credentials \\"
        echo "      --platform android"
        echo "  Und: Die allererste Fassung verlangt Google von Hand in der"
        echo "  Play Console hochgeladen - danach reicht der Knopf."
      else
        echo "  Details: expo.dev/accounts/stibe88."
      fi
    fi
    rm -f "$ANDROID_LOG"
  fi
fi

# Erst jetzt aufräumen: Die App-Build-Blöcke oben brauchen $WORKDIR/app
# noch.
rm -rf "$WORKDIR"

# Die Hilfsabbilder sind Zwischenschritte, keine Ergebnisse - die Marken
# weg, damit sie sich nicht Lauf für Lauf sammeln. Die Schichten bleiben
# im Bau-Zwischenspeicher, den weiter oben schon ein Deckel begrenzt.
docker image rm -f "$WEB_IMAGE" "$DEPS_IMAGE" >/dev/null 2>&1 || true

# Was dieser Lauf gekostet hat. Die Zahl ist die eigentliche Auskunft:
# Ein Update darf Platz brauchen, aber nicht bei jedem Mal denselben
# wieder - bleibt die Differenz Lauf für Lauf negativ, wächst etwas, das
# hier niemand aufräumt.
platz_notiz nachher
FREI_NACHHER=$(platz_frei_kb)
DIFF=$((FREI_NACHHER - FREI_VORHER))
zeit_merken "App-Builds anstossen (iOS, Android)"
zeiten_zeigen
echo "→ Platz:"
echo "  frei: $(numfmt --to=iec --from-unit=1024 "$FREI_NACHHER")"
if [ "$DIFF" -lt 0 ]; then
  echo "  dieser Lauf hat $(numfmt --to=iec --from-unit=1024 $((0 - DIFF))) gekostet"
elif [ "$DIFF" -gt 0 ]; then
  echo "  dieser Lauf hat $(numfmt --to=iec --from-unit=1024 "$DIFF") frei gemacht"
fi
echo "  Verlauf: $PLATZ_LOG"
docker system df 2>/dev/null | sed 's/^/  /'

# Der Fresser, den kein prune anfasst: die Ausgabe der Container selbst.
# Docker schreibt sie ohne Deckel in eine Datei je Container, und die
# wächst, solange der Container läuft - bei einem gesprächigen Dienst um
# Gigabytes im Jahr. Bewusst nur melden und nicht löschen: Das Protokoll
# ist das Erste, was man nach einer Störung braucht, und der richtige Ort
# für die Lösung ist ohnehin ein Deckel in der daemon.json (siehe
# deploy/README.md), nicht ein Wegwerfen bei jedem Bau.
DOCKER_ROOT="$(docker_root)"
if [ -d "$DOCKER_ROOT/containers" ]; then
  BIG=$(find "$DOCKER_ROOT/containers" -name '*-json.log' -size +100M 2>/dev/null || true)
  if [ -n "$BIG" ]; then
    echo "⚠ Container-Protokolle über 100 MB:"
    # shellcheck disable=SC2086
    du -h $BIG 2>/dev/null | sed 's/^/  /'
    echo "  Dauerhaft deckeln: /etc/docker/daemon.json (siehe deploy/README.md)."
  fi
fi

# ── Was Portainer selbst sagt ─────────────────────────────────────────
#
# Portainer läuft als Container auf demselben Rechner, und der Webhook
# beantwortet nur «angenommen». Was danach schiefgeht, steht in seinem
# Protokoll: ein gescheiterter Klon (Zugangsdaten abgelaufen), ein
# Compose-Fehler, ein Abbild, das er ziehen wollte. Bisher stand hier
# «steht allein in Portainers Protokoll» - eine Auskunft, die man sich
# per SSH holen musste, während dieses Skript ohnehin mit Docker
# spricht.
portainer_container() {
  docker ps --format '{{.Names}}|{{.Image}}' 2>/dev/null \
    | awk -F'|' '$2 ~ /portainer/ {print $1; exit}'
}

portainer_sagt() {
  local name zeilen
  name=$(portainer_container)
  [ -n "$name" ] || return 0
  # Nur ab dem Webhook und nur die Zeilen, die nach einem Fehler
  # aussehen: Portainer schreibt im Betrieb viel, und die halbe Ausgabe
  # eines Dienstes in eine Fehlermeldung zu kippen hilft niemandem.
  zeilen=$(docker logs --since "${HOOK_ZEIT:-5m}" "$name" 2>&1 \
    | grep -Ei 'err|fail|denied|fatal|unable|stack' \
    | tail -6 || true)
  [ -n "$zeilen" ] || return 0
  echo "  Portainer schreibt seit dem Webhook:"
  echo "$zeilen" | cut -c1-160 | sed 's/^/    /'
}

# Zu welchem Stack unser Container überhaupt gehört. Die Frage klingt
# nach einer Selbstverständlichkeit und ist der stillste aller Fälle:
# Wurde der Container einmal von Hand gestartet (docker run, oder ein
# Stack, den jemand später gelöscht hat), trägt er keine Compose-Marken -
# und dann wechselt ihn kein «Update the stack», egal wie oft der Webhook
# durchkommt. Portainer schreibt dazu nichts, weil bei ihm auch nichts
# schiefgeht.
unser_stack() {
  local stack dienst
  stack=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' \
    "$CONTAINER" 2>/dev/null || echo "")
  dienst=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.service"}}' \
    "$CONTAINER" 2>/dev/null || echo "")
  if [ -z "$stack" ]; then
    echo "  Achtung: $CONTAINER gehört zu keinem Stack - er trägt keine"
    echo "  Compose-Marken. Ein «Update the stack» fasst ihn dann nie an."
    return 0
  fi
  echo "  Unser Container gehört zum Stack «$stack»${dienst:+ (Dienst $dienst)} -"
  echo "  der Webhook muss zu genau diesem gehören."
}

# Wurde stattdessen ein *anderer* Stack neu ausgerollt, gehört der
# Webhook zu ihm. Das ist der dritte der drei Verdächtigen unten - hier
# nachgewiesen statt geraten: Ein Container, der seit dem Webhook neu
# entstanden ist und nicht unserer ist, kann nur von diesem Ausrollen
# stammen.
fremder_stack() {
  local jung
  jung=$(docker ps --format '{{.Names}}' 2>/dev/null | while read -r name; do
    [ "$name" = "$CONTAINER" ] && continue
    created=$(docker inspect -f '{{.Created}}' "$name" 2>/dev/null || echo "")
    stack=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' \
      "$name" 2>/dev/null || echo "")
    # Zeichenweiser Vergleich genügt: Beide Zeitangaben sind UTC in
    # derselben Schreibweise (RFC 3339), und dort ist «später» dasselbe
    # wie «grösser».
    if [ -n "$created" ] && [ "$created" \> "${HOOK_ZEIT:-9999}" ]; then
      echo "$name${stack:+ (Stack «$stack»)}"
    fi
  done | head -3)
  [ -n "$jung" ] || return 0
  echo "  Neu gestartet wurde stattdessen:"
  echo "$jung" | sed 's/^/    /'
  echo "    Der Webhook gehört also zu einem anderen Stack."
}

if [ -n "${PORTAINER_WEBHOOK_URL:-}" ]; then
  # Der alte Container bleibt bewusst stehen: Den Tausch macht Portainer
  # beim Ausrollen selbst. Scheitert es dort (etwa am Re-pull eines lokal
  # gebauten Abbilds), läuft der alte Stand einfach weiter - ein
  # misslungenes Update ist dann ein Nicht-Ereignis, kein Ausfall.
  NEW_IMAGE_ID=$(docker image inspect "$IMAGE" -f '{{.Id}}')
  echo "→ Löse den Portainer-Webhook aus …"
  # Portainer stellt sein Zertifikat auf Port 9443 selbst aus. Prüfen lässt
  # es sich deshalb nicht - und ohne die folgende Zeile bricht curl mit
  # einem Zertifikatsfehler ab, mitten im sonst fertigen Update.
  #
  # Bewusst als eigene Variable und nicht fest eingebaut: Wer Portainer
  # hinter einem richtigen Zertifikat betreibt, soll die Prüfung behalten.
  # Vertretbar ist das Abschalten nur, weil der Aufruf im eigenen Netz
  # bleibt und nichts Geheimes überträgt - die Adresse selbst ist das
  # Geheimnis, und die kennt der Angreifer dann ohnehin schon.
  INSECURE=""
  if [ "${PORTAINER_INSECURE:-0}" = "1" ]; then
    INSECURE="--insecure"
  fi

  # pullimage=false ist hier keine Feinheit, sondern Voraussetzung: Das
  # Abbild entsteht auf diesem Rechner und liegt in keiner Registry.
  # Portainer zieht vor dem Ausrollen standardmässig alle Abbilder des
  # Stacks neu - und scheitert dann mit «pull access denied for
  # homepilot-hub, repository does not exist». Der Stack bleibt auf dem
  # alten Stand, obwohl das neue Abbild fertig danebenliegt.
  HOOK_URL="$PORTAINER_WEBHOOK_URL"
  case "$HOOK_URL" in
    *pullimage=*) ;;
    *\?*) HOOK_URL="$HOOK_URL&pullimage=false" ;;
    *)    HOOK_URL="$HOOK_URL?pullimage=false" ;;
  esac

  # Bewusst ohne -f: Bei einem Fehler ist Portainers Antworttext die
  # eigentliche Auskunft ("pull access denied …"), und -f wirft ihn weg.
  # Genau das hat die Suche nach diesem Fehler unnötig lange gemacht.
  HOOK_BODY=$(mktemp)
  CURL_CODE=0
  # Ab wann Portainers eigenes Protokoll interessant wird. Es läuft als
  # Container auf demselben Rechner - was dort ab jetzt steht, gehört zu
  # diesem Ausrollen und beantwortet die Frage, die dieses Skript sonst
  # nur stellen kann («steht allein in Portainers Protokoll»).
  HOOK_ZEIT=$(date -u +%Y-%m-%dT%H:%M:%S)
  # shellcheck disable=SC2086
  HTTP_CODE=$(curl -sS $INSECURE -o "$HOOK_BODY" -w '%{http_code}' \
    --max-time 60 -X POST "$HOOK_URL") || CURL_CODE=$?

  case "${HTTP_CODE:-000}" in
    2*) OK_HOOK=1 ;;
    *)  OK_HOOK=0 ;;
  esac
  if [ "$CURL_CODE" != "0" ]; then
    OK_HOOK=0
  fi

  if [ "$OK_HOOK" != "1" ]; then
    echo ""
    if [ "$CURL_CODE" != "0" ]; then
      echo "✗ Der Portainer-Webhook war nicht erreichbar (curl-Code $CURL_CODE)."
    else
      echo "✗ Portainer hat das Ausrollen abgelehnt (HTTP $HTTP_CODE)."
    fi
    echo "  Das neue Abbild ist gebaut, aber nicht ausgerollt - der Hub läuft"
    echo "  mit dem BISHERIGEN Stand weiter. Das Haus ist also nicht offline."
    case "$CURL_CODE" in
      60|35|51)
        echo "  Ursache: Zertifikatsfehler. Portainer stellt sein Zertifikat"
        echo "  auf 9443 selbst aus - in $CREDENTIALS_FILE gehört die Zeile:"
        echo "    PORTAINER_INSECURE=1"
        ;;
      7|28)
        echo "  Ursache: Portainer war nicht erreichbar. Läuft der Container?"
        echo "    docker ps --filter name=portainer"
        ;;
    esac
    if [ "$HTTP_CODE" = "404" ]; then
      echo "  Ursache: Den Webhook gibt es nicht mehr. In Portainer unter"
      echo "  Stacks → homepilot → Webhook die Adresse ablesen und in"
      echo "  $CREDENTIALS_FILE als PORTAINER_WEBHOOK_URL eintragen."
    fi
    if grep -q "pull access denied" "$HOOK_BODY" 2>/dev/null; then
      echo "  Ursache: Portainer wollte das Abbild aus einer Registry holen."
      echo "  Es entsteht aber auf diesem Rechner und liegt in keiner."
      echo "  Dieses Skript hängt dafür 'pullimage=false' an - greift das"
      echo "  nicht, im Stack unter «Update the stack» Re-pull image AUS."
    fi
    # Was Portainer selbst sagt, gekürzt - der Text nennt oft genau das
    # Abbild und die Zeile, an der es hängt.
    if [ -s "$HOOK_BODY" ]; then
      echo "  Portainer sagt:"
      head -c 600 "$HOOK_BODY" | tr '\n' ' ' | fold -w 76 -s | sed 's/^/    /'
      echo ""
    fi
    rm -f "$HOOK_BODY"
    echo "  Von Hand ausrollen: Portainer → Stacks → homepilot →"
    echo "  Update the stack → Re-pull image AUS → Deploy."
    exit 1
  fi
  rm -f "$HOOK_BODY"

  # Der Webhook meldet nur «angenommen» - ob das Ausrollen gelingt,
  # entscheidet sich danach. Woran man den Erfolg erkennt: Der laufende
  # Container zeigt auf das frisch gebaute Abbild. Der Hub selbst kann
  # dabei kurz weg sein (der Tausch), deshalb zusätzlich auf /api/health
  # warten.
  echo "→ Warte auf den Wechsel …"
  # Grosszügig warten: Portainer klont bei Repo-Stacks erst das Repo neu,
  # erstellt dann den Container, und der Hub braucht seinen Start. 90
  # Sekunden waren dafür zu knapp - das Skript meldete «nicht gewechselt»,
  # während Portainer noch mitten in der Arbeit steckte.
  #
  # Fünf Minuten waren es auch: Gemeldet aus dem Haus mit dem Satz «im
  # Container steckt weiterhin 01b8bd89» - und eine halbe Stunde später
  # lief genau das gebaute Abbild. Portainer hatte gewechselt, nur eben
  # nach dem Ende der Wartezeit, und die Meldung behauptete etwas
  # Falsches. Zehn Minuten kosten nichts (der alte Stand läuft ja
  # weiter), und die Meldung darunter sagt seither «noch nicht».
  TICK=0
  for _ in $(seq 1 300); do
    sleep 2
    TICK=$((TICK + 1))
    if [ $((TICK % 15)) -eq 0 ]; then
      echo "→ Warte auf den Wechsel … ($((TICK * 2)) s)"
    fi
    RUNNING_IMAGE_ID=$(docker inspect -f '{{.Image}}' "$CONTAINER" 2>/dev/null || echo "keiner")
    if [ "$RUNNING_IMAGE_ID" = "$NEW_IMAGE_ID" ] \
       && curl -fsS -m 3 "http://127.0.0.1:8123/api/health" >/dev/null 2>&1; then
      echo ""
      echo "✓ Fertig - der Hub läuft mit dem frischen Abbild."
      echo "  (Der vorherige Stand bleibt als '$IMAGE:prev' liegen.)"
      exit 0
    fi
  done
  echo ""
  # Der Wechsel hat nicht innerhalb der Wartezeit geklappt. Bevor daraus
  # eine Diagnose wird: nachsehen, was tatsächlich läuft. Früher stand
  # hier pauschal «Portainer hat den Container nicht gewechselt» - auch
  # dann, wenn Portainer sauber gewechselt hatte und bloss der Hub nicht
  # hochkam. Das schickte die Fehlersuche in die falsche Richtung.
  RUNNING_IMAGE_ID=$(docker inspect -f '{{.Image}}' "$CONTAINER" 2>/dev/null || echo "keiner")
  NOW_COMMIT=$(docker exec "$CONTAINER" printenv HOMEPILOT_COMMIT 2>/dev/null || echo "")
  if [ "$RUNNING_IMAGE_ID" = "$NEW_IMAGE_ID" ]; then
    echo "✗ Der neue Stand läuft, antwortet aber nicht."
    echo "  Portainer hat also sauber gewechselt - der Hub selbst kommt"
    echo "  nicht hoch. Fast immer steht der Grund in der ersten"
    echo "  Fehlermeldung seines Protokolls:"
    echo ""
    docker logs --tail 40 "$CONTAINER" 2>&1 | sed 's/^/    /'
    echo ""
    echo "  Häufig ist es die config.yaml: ein Tippfehler, ein Block, der"
    echo "  eine Umgebungsvariable erwartet, die im Portainer-Stack fehlt."
    echo "  Ist der Fehler behoben, genügt ein Neustart des Containers -"
    echo "  neu bauen muss man dafür nicht:"
    echo "    docker restart $CONTAINER"
    echo ""
    echo "  Zurück auf den vorherigen Stand ginge notfalls so:"
    echo "    docker tag $IMAGE:prev $IMAGE && docker restart $CONTAINER"
    exit 1
  fi
  if [ "$RUNNING_IMAGE_ID" = "keiner" ]; then
    echo "✗ Portainer hat den Container entfernt, aber keinen neuen"
    echo "  gestartet."
    # Genau der Fall, für den die Marke da ist: Es läuft nichts mehr, und
    # das neue Abbild ist offenbar schuld. Zurück auf den letzten Stand,
    # der nachweislich lief, und noch einmal ausrollen.
    if [ -n "$PREV_IMAGE_ID" ]; then
      echo "→ Falle auf den vorherigen Stand zurück …"
      docker tag "$PREV_IMAGE_ID" "$IMAGE"
      # shellcheck disable=SC2086
      if curl -fsS $INSECURE -X POST "$PORTAINER_WEBHOOK_URL"; then
        for _ in $(seq 1 30); do
          sleep 2
          BACK=$(docker inspect -f '{{.Image}}' "$CONTAINER" 2>/dev/null || echo "keiner")
          if [ "$BACK" = "$PREV_IMAGE_ID" ]; then
            echo ""
            echo "✓ Der vorherige Stand läuft wieder. Das neue Abbild kam"
            echo "  nicht hoch - im Container-Log steht, warum:"
            echo "    docker logs --tail 200 $CONTAINER"
            exit 1
          fi
        done
      fi
      echo "✗ Auch der Rückfall kam nicht durch."
    fi
    echo "  Von Hand: Portainer → Stacks → homepilot →"
    echo "  Update the stack → Re-pull image AUS → Deploy."
  elif [ -n "$NOW_COMMIT" ] && [ "$NOW_COMMIT" = "$COMMIT" ]; then
    # Kein Fehler: Es lief schon der neueste Stand, und bei unverändertem
    # Git-Stand rollt Portainer nicht neu aus. Genau so sieht der Lauf
    # «nur ein iOS-Build, bitte» aus - der endete hier früher fälschlich
    # als Fehlermeldung, und der angestossene iOS-Build ging darin unter.
    echo "✓ Fertig - der Hub läuft bereits mit dem neuesten Stand ($COMMIT)."
    if [ "${HOMEPILOT_IOS_BUILD:-0}" = "1" ]; then
      echo "  Die App-Builds wurden angestossen - TestFlight und die Play"
      echo "  Console melden sich."
    fi
    exit 0
  else
    echo "✗ Portainer hat den Container noch nicht gewechselt - der alte"
    echo "  Stand läuft weiter (das Haus ist also nicht offline)."
    if [ -n "$NOW_COMMIT" ]; then
      echo "  Im Container steckt weiterhin $NOW_COMMIT, gebaut ist $COMMIT."
    fi
    # «Noch nicht» und nicht «nicht»: Dieselbe Meldung stand schon einmal
    # da, während Portainer bloss langsam war - eine halbe Stunde später
    # lief das gebaute Abbild. Wer das nicht weiss, sucht einen Fehler,
    # den es nicht gibt.
    echo "  Es kann auch bloss länger dauern. Ob es doch noch kam:"
    echo "    docker exec $CONTAINER printenv HOMEPILOT_COMMIT"
    echo "  Steht dort später $COMMIT, war es nur langsam - dann ist"
    echo "  nichts zu tun."
    # Portainers Protokoll, gefiltert auf die Zeilen ab dem Webhook.
    # Genau hier stand bisher «steht allein in Portainers Protokoll» -
    # eine Auskunft, die man nur per SSH bekam, während dieses Skript
    # ohnehin mit Docker spricht und das Protokoll lesen kann. Fast
    # immer steht dort der Klartext: ein gescheiterter Klon (Zugangsdaten
    # abgelaufen), ein Compose-Fehler, ein fehlendes Abbild.
    portainer_sagt
    # Schreibt Portainer gar nichts, ist die nächste Frage, ob es
    # überhaupt zuständig ist: zu welchem Stack unser Container gehört -
    # und ob stattdessen ein anderer neu ausgerollt wurde (Punkt 3 unten,
    # nachgewiesen statt geraten).
    unser_stack
    fremder_stack
    echo "  Der Webhook meldet nur «angenommen»; was danach schiefgeht,"
    echo "  steht sonst allein in Portainers Protokoll - und das führt"
    echo "  fast immer auf einen dieser drei Punkte:"
    echo "    1. «Re-pull image» ist im Stack an. Das Abbild entsteht hier"
    echo "       und liegt in keiner Registry, das Ziehen scheitert und"
    echo "       reisst das ganze Ausrollen mit. Ausschalten."
    echo "    2. Der Stack zeigt auf einen anderen Zweig als den gebauten"
    echo "       ($BRANCH). Dann klont Portainer etwas anderes."
    echo "    3. Der Webhook gehört zu einem anderen Stack."
    echo "  Von Hand: Portainer → Stacks → homepilot →"
    echo "  Update the stack → Re-pull image AUS → Deploy."
  fi
  exit 1
else
  echo "  Jetzt in Portainer: Stacks → homepilot → Update the stack → Deploy."
  echo "  Der alte Container läuft bis dahin weiter."
fi
