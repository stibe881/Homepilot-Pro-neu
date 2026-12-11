# Hub-Abbild für den Dauerbetrieb (Raspberry Pi, NAS, Mini-PC).
#
# Bauen und starten am einfachsten über die docker-compose.yml im
# Wurzelverzeichnis – siehe deploy/README.md.

FROM python:3.12-slim

# Ohne das puffert Python stdout – der Einrichtungs-QR-Code erschiene
# nie in `docker logs`.
ENV PYTHONUNBUFFERED=1

# ffmpeg packt den RTSP-Strom der Kameras in HLS um, das iPhone und iPad
# von Haus aus abspielen. Ohne ffmpeg gibt es Standbilder, aber kein
# Live-Bild – neu codiert wird dabei nichts, das kostet also kaum Rechenzeit.
#
# PAKETE_STAND: Das Bau-Skript setzt hier den laufenden Monat ein. Das
# Abbild entsteht seit Punkt 770 in Schichten, die Docker wiederverwendet
# - ohne diesen Wert blieben ffmpeg und alle Python-Pakete für immer auf
# dem Stand des ersten Baus stehen. So entstehen sie einmal im Monat neu,
# und dazwischen kostet ein Update nur noch die Code-Schicht.
ARG PAKETE_STAND=unbekannt
RUN echo "Systempakete, Stand $PAKETE_STAND" \
    && apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
        tesseract-ocr tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/*

# Abhängigkeiten zuerst, damit Docker sie beim Ändern von Code nicht
# jedes Mal neu installiert. Im Container sind alle optionalen
# Integrationsbibliotheken dabei (Ring, Roborock, Cast, Android TV, Tuya,
# PlayStation) –
# auf einem Hub-Server zählt Vollständigkeit mehr als Abbildgrösse.
#
# **Die Liste muss alle Extras aus core/extras.py enthalten.** Ein Test
# hält das fest (tests/test_extras_abbild.py), und zwar weil genau das
# schiefging: `beleg` (pypdf, für das Lesen von Gutschein-Belegen) kam
# als Extra dazu, aber nicht hierher. Im Haus stand danach auf der
# Systemseite «Gutschein-Belege lesen fehlt» samt einem Befehl zum
# Nachinstallieren - und der lief auf dem Docker-Host, wo es gar kein
# pip gibt und der Hub gar nicht wohnt. Ein Extra, das hier fehlt, ist
# auf einem Abbild-Hub nicht nachinstallierbar, sondern schlicht nicht
# da.
WORKDIR /app
#
# Der Kommentar oben stimmte lange nicht (Punkt 770): Der Code wurde
# VOR der Installation kopiert, und damit machte jede geänderte Zeile die
# Schicht mit sämtlichen Paketen ungültig. Jetzt steht hier zuerst nur
# die pyproject.toml und ein leeres Paket als Platzhalter - pip braucht
# etwas, das es installieren kann, um die Abhängigkeiten aufzulösen. Der
# echte Code kommt weiter unten in einer eigenen, kleinen Schicht.
COPY pyproject.toml ./
RUN mkdir homepilot && touch homepilot/__init__.py
# gcc nur für diese eine Schicht: `pyremoteplay` (Extra playstation,
# Punkt 643) hängt hart an `netifaces`, und das hat kein Rad für Python
# 3.12 - pip baut es aus der Quelle. Danach kommt der Compiler wieder
# weg; in derselben RUN-Zeile, sonst bliebe er in einer Zwischenschicht
# und das Abbild wäre um hundert Megabyte schwerer.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && pip install --no-cache-dir ".[roborock,cast,androidtv,ring,overkiz,pitboss,speech,tuya,apns,beleg,ocr,bild,playstation,nintendo,xgimi,youtube,jarvis]" \
    && apt-get purge -y --auto-remove gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

# yt-dlp eigens und täglich frisch: YouTube sperrt es regelmässig aus,
# und «ein Update holt die neuste Fassung» (docs/beamer.md) muss auch
# mit wiederverwendeten Schichten wahr bleiben. Das Bau-Skript setzt das
# Datum ein; am selben Tag ein zweites Mal kostet es nichts.
ARG YTDLP_STAND=unbekannt
RUN echo "yt-dlp, Stand $YTDLP_STAND" \
    && pip install --no-cache-dir --upgrade "yt-dlp[default]"

# Erst jetzt der Code - die einzige Schicht, die bei einem gewöhnlichen
# Update neu entsteht. `--no-deps`: Die Abhängigkeiten liegen schon da,
# hier wird nur der Platzhalter durch das echte Paket ersetzt.
COPY homepilot ./homepilot
RUN pip install --no-cache-dir --no-deps --force-reinstall .

# Nicht als root laufen lassen.
RUN useradd --create-home --uid 1000 homepilot
USER homepilot

EXPOSE 8123

# Ob der Hub noch antwortet - nicht bloss, ob der Prozess noch existiert.
# Ein hängender Hub sah für Docker bisher kerngesund aus, und der
# Neustart-Mechanismus griff nie. Der Aufruf ist absichtlich ohne Token:
# /api/health sagt nur, dass die Anwendung antwortet, und verrät nichts.
#
# start-period ist grosszügig: Beim ersten Start verbindet sich der Hub
# mit CCU, Bridge und Broker, und das darf dauern, ohne dass er dabei als
# krank gilt.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8123/api/health', timeout=4).status == 200 else 1)"

# Der Pfad zur Konfiguration wird als Volume hereingereicht.
# Welcher Stand hier läuft. Ohne das lässt sich nach einem Update nicht
# unterscheiden, ob der Container wirklich neu ist oder ob Portainer das
# alte Abbild noch einmal ausgerollt hat.
ARG GIT_COMMIT=unbekannt
# Der Stand, den GitHub kennt - vor den örtlichen Zusammenführungen des
# Bau-Skripts. Nur von ihm aus lässt sich sagen, was ein Update noch
# brächte (api/routes/system.py, update_vorschau).
ARG GIT_BASE=unbekannt
# Aus welchem Zweig gebaut wurde. Der Update-Dienst auf dem Host riet ihn
# sonst ein zweites Mal - und lag falsch, sobald beide Seiten die
# Zugangsdatei verschieden lasen.
ARG GIT_BRANCH=main
ARG BUILD_TIME=unbekannt
ENV HOMEPILOT_COMMIT=$GIT_COMMIT
ENV HOMEPILOT_BASE_COMMIT=$GIT_BASE
ENV HOMEPILOT_BRANCH_BUILT=$GIT_BRANCH
ENV HOMEPILOT_BUILD_TIME=$BUILD_TIME

ENV HOMEPILOT_CONFIG=/config/config.yaml
CMD ["sh", "-c", "python -m homepilot -c \"$HOMEPILOT_CONFIG\""]
