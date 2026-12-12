"""Die Routen der Durchsage im 3D-Haus (Punkt 788).

Zimmer antippen, Satz antippen, der Lautsprecher im Zimmer spricht. Alles, was
entscheidbar ist, steht rein in ``core/haus3ddurchsage.py``; hier nur das, was
Anfragen, Rechte und Boxen verbindet. Drei Dinge gelten, und je ein Test hält sie
fest:

* **Geschaltet wird nur über die Befehlsroute der Kacheln** - je Box ein
  ``play_url``. Dort sitzen Kindersperre, Raumschranke, Probierkonto und das
  Zugriffsprotokoll; ein eigener Weg zu den Geräten gäbe es hier nicht (der
  Quellwächter sucht danach). Der Nachtruhe-Deckel des Tonmeisters greift darunter.
* **Der Text bleibt dem Hub**: nie im Log, nie im Verlauf. Das Log schreibt
  ``haus3d_durchsage user=… ziel=… boxen=n ok=n`` und sonst nichts.
* **Eine Route, ein Satz**: Ein Anwendungsfehler ist 404, 409 oder 422, nie 401, 403
  oder 429 - die Brücke liest diese drei hausweit als «Zutritt verloren» und «gebremst».
  Die einzige 403 hier ist ``durchsage_recht_fehlt`` (ein Recht, das fehlt), und die
  Seite bietet nie an, was sie nicht darf (``darf`` der Antwort). Auch der Doppeltipp
  ist deshalb ein 409.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ...core import haus3ddienst, haus3ddurchsage, say, zugriff
from ...core.einstellungen import verschmelzen
from ...core.errors import HomePilotError
from ...core.users import Capability, Role, User, kid_rooms
from ..context import ApiContext
from ..models import PREFS_BYTES, CommandRequest

log = logging.getLogger(__name__)

#: Wie gross ein Körper höchstens sein darf (ein Satz, ein Ziel, eine Liste).
MAX_KOERPER = 8 * 1024

#: Wie lange eine Box höchstens braucht, bis sie den Befehl angenommen hat - und wie
#: lange eine zweite Durchsage auf die Box wartet, die gerade spricht.
BOXFRIST = 15.0

#: So viele Boxen gleichzeitig. Mehr gibt der Hub nicht auf einmal in die Welt: Eine
#: Durchsage «an alle» soll nicht dreissig Befehle auf einen Schlag lostreten.
GLEICHZEITIG = 8

SATZ_FORM = "Die Anfrage passt nicht - sie braucht einen Satz, ein Ziel und eine Lautstärke."
SATZ_BELEGT = "Es läuft gerade eine Durchsage."
SATZ_ADRESSE = "Der Hub weiss nicht, unter welcher Adresse ihn die Lautsprecher erreichen."
SATZ_KEIN_RAUM = "Dieses Zimmer gibt es nicht."
SATZ_RUHE_FORM = "Die Ruhezeit braucht ein Zimmer und «an», «von» und «bis»."
SATZ_SAETZE_FORM = "Die Sätze brauchen ein Zimmer und eine Liste."
SATZ_SCHALTER_FORM = "Der Schalter braucht «kinder» (ja oder nein)."
SATZ_KEIN_RECHT_RUHE = "Die Ruhezeit richtet ein, wer Geräte bearbeiten darf."
SATZ_KEIN_RECHT_UEBERGEHEN = "Die Ruhezeit übergehen können nur die Erwachsenen im Haus."
SATZ_KEIN_RECHT_SCHALTER = "Diesen Schalter stellt nur der Besitzer."
SATZ_KEIN_RECHT_SAETZE = "Eigene Sätze haben nur die Erwachsenen."
SATZ_VERSCHLUCKT = "Der Hub hat sich dabei verschluckt - Näheres steht in seinem Log."
SATZ_FRIST = "Die Box hat nicht rechtzeitig geantwortet."
SATZ_KIND_OHNE_ZIMMER = "Dir ist noch kein Zimmer zugeteilt - die Erwachsenen im Haus können das einstellen."


def durchsage_recht_fehlt(satz: str) -> HTTPException:
    """Die eine 403 dieser Datei: Dieses Konto darf das nicht.

    An genau einer Stelle, damit der Wächter der Statuszahlen (test_haus3d_erweiterungen)
    sie als Recht erkennt und jede weitere als Fehler meldet. Die Seite fragt nie nach
    etwas, das ihr ``darf`` verneint."""
    return HTTPException(status_code=403, detail=satz)


def registrieren(
    app: FastAPI,
    ctx: ApiContext,
    *,
    bewohner: Callable[[Request], User],
    sichtbar: Callable[[User, Any], list[dict[str, Any]]],
    endpunkt: Callable[[str, str], Any],
    koerper: Callable[[Request, int], Awaitable[bytes]],
    objekt: Callable[[bytes | str], dict[str, Any] | None],
) -> None:
    """Die Routen unter ``/api/haus3d/durchsage`` einhängen.

    Die Hilfen kommen von ``haus3d.register`` herein, statt hier noch einmal gebaut zu
    werden: Dieselbe Anmeldung (Token nur im Kopf, Gast draussen), dieselbe Sicht
    (Kind ohne Raumliste sieht keine Kamera), derselbe Weg zur Befehlsroute."""
    hub = ctx.hub
    schutz = haus3ddurchsage.Tippschutz()
    # Je Box eine Sperre: Zwei Durchsagen auf eine Box übereinander merkten sich
    # gegenseitig als «vorher» - die zweite stellte nachher die Lautstärke der ersten
    # zurück, und die Box blieb auf 70 stehen.
    sperren: dict[str, asyncio.Lock] = {}
    # Die Aufgaben «danach zurückstellen» hängen hier, bis sie fertig sind: Eine Aufgabe
    # ohne Halter sammelt der Speicherbereiniger mitten im Lauf ein.
    zurueck_aufgaben: set[asyncio.Task[None]] = set()

    def kind_ohne_zimmer(user: User) -> bool:
        """Ein Kind ohne eigene Zimmer: «nur in die eigenen» heisst bei ihm nirgends.

        ``darf_raum`` gibt ihm das ganze Haus (ohne Schranke gilt alles), das Senden aber lehnt es
        ab (``urteil_durchsage``): Das Blatt zeigte sonst alle Zimmer samt «Geht an: …» und
        scheiterte bei jedem Satz mit «Kein Lautsprecher erreichbar»."""
        return ist_kind(user) and not kid_rooms(user.role, user.rooms, user.simple_rooms)

    def sichtbare_zimmer(user: User) -> list[str]:
        """Die Zimmer, die dieses Konto sehen darf - was es nicht sieht, kommt nirgends vor."""
        if kind_ohne_zimmer(user):
            return []
        return [raum for raum in hub.known_rooms() if user.darf_raum(raum)]

    def eigene_prefs(user: User) -> dict[str, Any]:
        for zeile in hub.data.get("user_prefs"):
            if isinstance(zeile, dict) and zeile.get("user") == user.name:
                prefs = zeile.get("prefs")
                return prefs if isinstance(prefs, dict) else {}
        return {}

    def im_vorrat(text: str) -> bool:
        ordner = say.cache_dir(hub)
        return ordner is not None and say.cached_audio(ordner, text.strip()) is not None

    def ist_kind(user: User) -> bool:
        return bool(user.role == Role.KID)

    def darf_einrichten(user: User) -> bool:
        # Dieselbe Frage wie beim Speichern des Plans: Geräte einrichten, kein Probierkonto -
        # eine gespeicherte Ruhezeit gilt im ganzen Haus und ist nichts «nur zum Schein».
        # Und kein geteiltes Wandtablet: Es darf die Ruhezeit nicht übergehen, und wer sie
        # einfach ausschalten könnte, bevor er sendet, hätte sie nur umständlicher übergangen.
        return haus3ddienst.darf_zeichnen(user) and not user.shared

    def darf(user: User) -> dict[str, bool]:
        return {
            # Ein Kind darf nur, wenn der Besitzer es erlaubt hat: Das Blatt bietet sonst gar nichts
            # an, statt es anzubieten und mit einer 403 abzuweisen (die die Brücke als verlorenen
            # Zutritt liest).
            "senden": haus3ddurchsage.darf_durchsagen(
                user.can(Capability.CONTROL),
                ist_kind(user),
                hub.haus3d.durchsage_kinder_erlaubt(),
                not kind_ohne_zimmer(user),
            ),
            "ruhe_einrichten": darf_einrichten(user),
            "ruhe_uebergehen": haus3ddurchsage.darf_ruhe_uebergehen(user),
            "kinder_schalter": user.can(Capability.MANAGE_USERS) and not user.sandbox,
            "saetze_bearbeiten": not ist_kind(user),
        }

    # ── Lesen ──────────────────────────────────────────────────────────

    def lage(user: User) -> dict[str, Any]:
        """Alles, was das Blatt zum Zeichnen braucht - nur, was dieses Konto sieht."""
        jetzt = hub.haus3d.uhr()
        zimmer = sichtbare_zimmer(user)
        # Ohne Zimmer keine Geräte: Auch die Lautsprecher ohne Zimmer (``ohne_zimmer``) gehen ein
        # Kind ohne eigene Zimmer nichts an.
        geraete = [] if kind_ohne_zimmer(user) else sichtbar(user, hub.registry.all())
        ruhen = hub.haus3d.durchsage_ruhe_lesen()
        minute = haus3ddurchsage.minute_von(jetzt)
        je_raum = haus3ddurchsage.boxen_je_raum(geraete)
        belegt = haus3ddurchsage.belegung(geraete, jetzt)
        melder = haus3ddurchsage.melder_raeume(geraete)
        raeume = []
        for raum in zimmer:
            eintrag = ruhen.get(raum)
            raeume.append(
                {
                    "name": raum,
                    "boxen": [
                        {"id": box["id"], "name": box.get("name") or box["id"]}
                        for box in je_raum.get(raum, [])
                    ],
                    "melder": raum in melder,
                    "belegt": belegt.get(raum),
                    "ruhe": eintrag,
                    "ruht": haus3ddurchsage.ruhe_gilt(eintrag, minute),
                }
            )
        saetze = haus3ddurchsage.saetze_fuer(eigene_prefs(user), ist_kind(user))
        antwort: dict[str, Any] = {
            "ok": True,
            "jetzt": jetzt,
            "darf": darf(user),
            "freitext_moeglich": bool(say.spricht_piper(hub)),
            "raeume": raeume,
            "etagen": hub.haus3d.etagen_lesen(zimmer),
            "ohne_zimmer": len(je_raum.get("", [])),
            "saetze": saetze,
            # Was der Hub ohne lokale Stimme ablehnen würde: Das Blatt graut diese Sätze aus, statt sie
            # anzubieten und mit «keine Stimme» scheitern zu lassen.
            "saetze_gesperrt": haus3ddurchsage.gesperrte_saetze(
                saetze, bool(say.spricht_piper(hub)), im_vorrat
            ),
            "verlauf": hub.haus3d.durchsage_verlauf_lesen(user.name),
            "lautstaerken": list(haus3ddurchsage.LAUTSTAERKEN),
            "standard_lautstaerke": haus3ddurchsage.STANDARD_LAUTSTAERKE,
            "max_lautstaerke": haus3ddurchsage.KIND_LAUTSTAERKE_MAX if ist_kind(user) else max(haus3ddurchsage.LAUTSTAERKEN),
            "max_text": haus3ddurchsage.MAX_TEXT,
            "max_saetze_je_raum": haus3ddurchsage.MAX_SAETZE_JE_RAUM,
        }
        # Der Schalter steht nur dem, der ihn stellen darf - für alle anderen wäre er
        # eine Auskunft über die Hausregeln, die sie nichts angeht.
        if antwort["darf"]["kinder_schalter"]:
            antwort["kinder_erlaubt"] = hub.haus3d.durchsage_kinder_erlaubt()
        if kind_ohne_zimmer(user) and hub.haus3d.durchsage_kinder_erlaubt():
            antwort["hinweis"] = SATZ_KIND_OHNE_ZIMMER
        return antwort

    @app.get("/api/haus3d/durchsage")
    async def haus3d_durchsage_lesen(request: Request) -> JSONResponse:
        """Was das Durchsage-Blatt wissen muss (Punkt 788).

        Je sichtbarem Zimmer die Lautsprecher darin, ob sich dort etwas bewegt (nur wo ein
        Melder steht), die Ruhezeit und ob sie gerade gilt; dazu die Etagen des Plans mit
        der Zuordnung Plan-Raum → Zimmer des Hubs (die Seite liest nie einen Namen aus dem
        Plan), die Sätze, der eigene Verlauf **ohne Text** und was dieses Konto darf. Ein
        Zimmer, das die Person nicht sehen darf, steht nirgends - auch nicht als
        «übersprungen»."""
        user = bewohner(request)
        return JSONResponse(lage(user), headers={"Cache-Control": "no-store"})

    # ── Senden ─────────────────────────────────────────────────────────

    async def zurueckstellen(box: str, gemerkt: dict[str, dict[str, Any]], sperre: asyncio.Lock) -> None:
        """Nach der Durchsage den Zustand der Box wiederherstellen - und erst dann die Sperre geben."""
        try:
            await hub.ton.durchsage_zurueck(gemerkt)
        except Exception:
            log.debug("haus3d_durchsage zurueckstellen gescheitert", exc_info=True)
        finally:
            sperre.release()

    async def an_eine_box(
        box: str, url: str, lautstaerke: int, user: User, request: Request, testmodus: bool
    ) -> str | None:
        """Eine Durchsage auf eine Box legen. ``None`` heisst: angenommen - sonst der Satz, warum nicht.

        Reihenfolge: Sperre holen, **dann** den Zustand merken (sonst läse die zweite Durchsage
        die Lautstärke der ersten als «vorher»), dann der Befehl über die Befehlsroute. Die
        Sperre bleibt bis nach dem Zurückstellen: Auf einer Box, die noch spricht, wartet die
        nächste Durchsage höchstens ``BOXFRIST``."""
        sperre = sperren.setdefault(box, asyncio.Lock())
        try:
            await asyncio.wait_for(sperre.acquire(), BOXFRIST)
        except TimeoutError:
            return SATZ_BELEGT
        uebergeben = False
        try:
            ton = getattr(hub, "ton", None)
            gemerkt = {} if testmodus or ton is None else ton.zustand_merken([box])
            try:
                await asyncio.wait_for(
                    endpunkt("/api/entities/{entity_id}/command", "POST")(
                        box,
                        CommandRequest(command="play_url", data={"url": url, "volume": lautstaerke}),
                        request,
                    ),
                    BOXFRIST,
                )
            except HTTPException as fehler:
                # Ein Satz für die Rückmeldung - nie die Zahl: Eine Absage der Befehlsroute
                # gilt dieser einen Box, nicht dem Zutritt zum ganzen Haus.
                return str(fehler.detail)
            except TimeoutError:
                return SATZ_FRIST
            except Exception:
                log.exception("haus3d_durchsage box_gescheitert user=%s", user.name)
                return SATZ_VERSCHLUCKT
            if not testmodus and ton is not None:
                aufgabe = asyncio.create_task(zurueckstellen(box, gemerkt, sperre))
                zurueck_aufgaben.add(aufgabe)
                aufgabe.add_done_callback(zurueck_aufgaben.discard)
                uebergeben = True
            return None
        finally:
            if not uebergeben:
                sperre.release()

    def grund_satz(uebersprungen: list[dict[str, str]]) -> str:
        """Warum niemand angesprochen wird - der deutsche Satz zum häufigsten Grund."""
        gruende = {eintrag["grund"] for eintrag in uebersprungen}
        if "niemand" in gruende:
            return haus3ddurchsage.SATZ_NIEMAND
        if "ruhe" in gruende:
            return haus3ddurchsage.SATZ_RUHE
        return haus3ddurchsage.SATZ_KEINE_BOX

    def absage(satz: str, aufgeloest: dict[str, Any] | None = None, grund: str = "") -> JSONResponse:
        """Ein Anwendungsfehler als 409 mit Satz und, wenn bekannt, den Gründen je Zimmer."""
        inhalt: dict[str, Any] = {"ok": False, "detail": satz, "grund": grund}
        if aufgeloest is not None:
            inhalt["uebersprungen"] = aufgeloest["uebersprungen"]
        return JSONResponse(inhalt, status_code=409, headers={"Cache-Control": "no-store"})

    def invalide(satz: str) -> JSONResponse:
        return JSONResponse(
            {"ok": False, "detail": satz}, status_code=422, headers={"Cache-Control": "no-store"}
        )

    @app.post("/api/haus3d/durchsage")
    async def haus3d_durchsage_senden(request: Request) -> JSONResponse:
        """Eine Durchsage senden (Punkt 788).

        Körper ``{"text", "ziel": {"art": "raeume"|"alle"|"etage"|"belegt", …}, "lautstaerke"?,
        "ruhe_uebergehen"?}``. Der Weg: Rechte, Ziel auflösen (nur mit der sichtbaren Liste
        der Person), Ruhezeit, Ton, dann je Box der Befehl über die Befehlsroute -
        **gleichzeitig**, nicht nacheinander: Bei zehn Boxen wäre sonst die letzte eine halbe
        Minute nach der ersten dran.

        Freitext (alles ausser den sechs festen Sätzen, auch die eigenen Listen der Person)
        nur mit lokaler Stimme - ohne sie ginge der Text an Google. Niemand zu erreichen (kein Lautsprecher, überall
        Ruhezeit, nirgends Bewegung) ist ein 409 mit dem Grund; es geht nie still an andere.
        Das Probierkonto macht keinen Ton und ruft keine Box an: Die Befehlsroute nimmt
        den Befehl im Testmodus an und protokolliert ihn so."""
        user = bewohner(request)
        roh = objekt(await koerper(request, MAX_KOERPER))
        if roh is None:
            return invalide(SATZ_FORM)

        # Zuerst die Rechte, dann die Form: Ein Konto, das nie durchsagen darf, erfährt nichts
        # darüber, was an seiner Anfrage sonst noch nicht stimmt.
        roher_text = roh.get("text")
        urteil = zugriff.urteil_durchsage(
            user,
            hub.registry.all(),
            None,
            kinder_erlaubt=hub.haus3d.durchsage_kinder_erlaubt(),
            kind_text=roher_text if isinstance(roher_text, str) else None,
        )
        if urteil.art == zugriff.VERBOTEN:
            raise durchsage_recht_fehlt(urteil.satz)
        if urteil.art == zugriff.KEINE_ZIELE:
            return absage(urteil.satz, grund="keine_box")
        try:
            text = haus3ddurchsage.text_pruefen(roher_text)
            ziel = haus3ddurchsage.ziel_pruefen(roh.get("ziel"))
            lautstaerke = haus3ddurchsage.lautstaerke_pruefen(
                roh.get("lautstaerke"), kind=ist_kind(user)
            )
        except ValueError as ungueltig:
            return invalide(str(ungueltig))
        uebergehen = roh.get("ruhe_uebergehen") is True
        if uebergehen and not haus3ddurchsage.darf_ruhe_uebergehen(user):
            raise durchsage_recht_fehlt(SATZ_KEIN_RECHT_UEBERGEHEN)

        # «Freitext» ist alles, was nicht einer der festen Sätze ist - auch ein Satz aus «Eigene
        # Sätze je Zimmer»: Den schreibt jeder Erwachsene frei, und er ginge sonst am Verbot
        # vorbei, Freitext an Google zu schicken.
        freitext = not haus3ddurchsage.ist_fester_satz(text)
        if freitext and not say.spricht_piper(hub) and not im_vorrat(text):
            # Ein Satz, der schon einmal gesprochen wurde, liegt im Vorrat und braucht
            # weder Stimme noch Netz - alles andere ginge ohne lokale Stimme an Google.
            return absage(haus3ddurchsage.SATZ_KEINE_STIMME, grund="keine_stimme")

        geraete = sichtbar(user, hub.registry.all())
        zimmer = sichtbare_zimmer(user)
        jetzt = hub.haus3d.uhr()
        aufgeloest = haus3ddurchsage.aufloesen(
            ziel,
            geraete,
            hub.haus3d.etagen_lesen(zimmer),
            zimmer,
            hub.haus3d.durchsage_ruhe_lesen(),
            jetzt,
            haus3ddurchsage.minute_von(jetzt),
            uebergehen,
        )
        boxen: list[str] = aufgeloest["boxen"]
        if not boxen:
            return absage(grund_satz(aufgeloest["uebersprungen"]), aufgeloest, "niemand_erreichbar")

        # Erst jetzt, da wirklich etwas gesendet würde, zählt der Doppeltipp: Wer «niemand»
        # zur Antwort bekam und es noch einmal versucht, bekommt nicht «eben schon gesendet».
        schluessel = f"{' '.join(text.split()).casefold()}|{json.dumps(ziel, sort_keys=True)}"
        gebremst = schutz.pruefen(user.name, schluessel, time.monotonic())
        if gebremst is not None:
            return absage(gebremst, grund="zu_schnell")

        # Ging nichts hinaus, gibt der Weg seinen Platz im Doppeltipp-Schutz wieder frei.
        def zurueck() -> None:
            schutz.freigeben(user.name, schluessel)

        testmodus = urteil.art == zugriff.TESTMODUS
        url = ""
        if not testmodus:
            # Die Adresse der Anfrage nur, wenn sie taugt (Heimnetz oder die eingestellte) - den
            # Host-Kopf bestimmt der Absender. Gemerkt wird sie hier nicht: Das tun die alten
            # Wege, und eine Seite, die ein Fremder auf einen anderen Host richtet, soll die
            # gemerkte Adresse des Hauses nicht verschieben.
            adresse = say.adresse_der_anfrage(hub, str(request.base_url))
            if not adresse:
                zurueck()
                return absage(SATZ_ADRESSE, grund="adresse")
            try:
                audio = await say.audio_fuer(hub, text, nur_lokal=freitext, merken=not freitext)
            except HomePilotError as stimmfehler:
                zurueck()
                return absage(str(stimmfehler), grund="keine_stimme" if freitext else "ton")
            url = f"{adresse}/api/broadcast/{hub.snapshots.put(audio)}.mp3"

        gleichzeitig = asyncio.Semaphore(GLEICHZEITIG)

        async def begrenzt(box: str) -> str | None:
            async with gleichzeitig:
                return await an_eine_box(box, url, lautstaerke, user, request, testmodus)

        antworten = await asyncio.gather(*(begrenzt(box) for box in boxen))
        namen = {g["id"]: g.get("name") or g["id"] for g in geraete}
        fehler = [
            {"box": str(namen.get(box, box)), "grund": grund}
            for box, grund in zip(boxen, antworten, strict=True)
            if grund is not None
        ]
        gelungen = len(boxen) - len(fehler)
        if not gelungen:
            zurueck()
        # Kein Text, kein Zimmer, keine Kamera im Log - nur wer, wie weit und wie viele.
        log.info(
            "haus3d_durchsage user=%s ziel=%s boxen=%d ok=%d",
            user.name,
            ziel["art"],
            len(boxen),
            gelungen,
        )
        if gelungen and not testmodus:
            hub.haus3d.durchsage_verlauf_anfuegen(user.name, aufgeloest["ziel_text"])
        return JSONResponse(
            {
                "ok": gelungen > 0,
                "gesendet": gelungen,
                "fehler": fehler,
                "raeume": aufgeloest["raeume"],
                "uebersprungen": aufgeloest["uebersprungen"],
                "ziel_text": aufgeloest["ziel_text"],
                "testmodus": testmodus,
                "verlauf": hub.haus3d.durchsage_verlauf_lesen(user.name),
            },
            headers={"Cache-Control": "no-store"},
        )

    # ── Einrichten ─────────────────────────────────────────────────────

    @app.post("/api/haus3d/durchsage/ruhe")
    async def haus3d_durchsage_ruhe(request: Request) -> JSONResponse:
        """Die Ruhezeit eines Zimmers setzen oder wegnehmen (Punkt 788).

        Körper ``{"raum", "an", "von", "bis"}`` oder ``{"raum", "entfernen": true}``. Nur, wer
        Geräte bearbeiten darf, und nie das Probierkonto. Das Zimmer muss eines sein, das
        dieses Konto sieht: Ein Zimmer, das es nicht gibt, ist eine 404."""
        user = bewohner(request)
        if not darf_einrichten(user):
            raise durchsage_recht_fehlt(SATZ_KEIN_RECHT_RUHE)
        roh = objekt(await koerper(request, MAX_KOERPER))
        raum = roh.get("raum") if roh is not None else None
        if roh is None or not isinstance(raum, str) or not raum:
            return invalide(SATZ_RUHE_FORM)
        if raum not in sichtbare_zimmer(user):
            raise HTTPException(status_code=404, detail=SATZ_KEIN_RAUM)
        if roh.get("entfernen") is True:
            hub.haus3d.durchsage_ruhe_setzen(raum, None)
            return JSONResponse({"ok": True, "ruhe": None}, headers={"Cache-Control": "no-store"})
        try:
            eintrag = haus3ddurchsage.ruhe_pruefen(roh)
        except ValueError as fehler:
            return invalide(str(fehler))
        hub.haus3d.durchsage_ruhe_setzen(raum, eintrag)
        return JSONResponse({"ok": True, "ruhe": eintrag}, headers={"Cache-Control": "no-store"})

    @app.post("/api/haus3d/durchsage/saetze")
    async def haus3d_durchsage_saetze(request: Request) -> JSONResponse:
        """Die eigenen Sätze für ein Zimmer setzen (Punkt 788).

        Körper ``{"raum", "saetze": [...]}``; höchstens acht je Zimmer, je 200 Zeichen. Sie
        sind **persönlich** (``durchsageRaeume`` in den Einstellungen der Person), nicht
        die des Hauses. Ein Kind hat keine eigenen: Es sagt nur die festen Sätze."""
        user = bewohner(request)
        if ist_kind(user):
            raise durchsage_recht_fehlt(SATZ_KEIN_RECHT_SAETZE)
        roh = objekt(await koerper(request, MAX_KOERPER))
        raum = roh.get("raum") if roh is not None else None
        if roh is None or not isinstance(raum, str) or not raum or not isinstance(roh.get("saetze"), list):
            return invalide(SATZ_SAETZE_FORM)
        if raum not in sichtbare_zimmer(user):
            raise HTTPException(status_code=404, detail=SATZ_KEIN_RAUM)
        if any(isinstance(satz, str) and not haus3ddurchsage.kodierbar(satz) for satz in roh["saetze"]):
            return invalide(haus3ddurchsage.SATZ_UNLESBAR)
        neu = haus3ddurchsage.saetze_bereinigen(roh["saetze"], haus3ddurchsage.MAX_SAETZE_JE_RAUM)
        bestand = eigene_prefs(user)
        je_raum = {
            name: liste
            for name, liste in haus3ddurchsage.saetze_fuer(bestand, False)["raeume"].items()
            if name != raum
        }
        if neu:
            je_raum[raum] = neu
        zusammen = verschmelzen(bestand, {"durchsageRaeume": je_raum})
        # Wie ``PUT /api/prefs``: Gemessen wird, was liegen bleibt.
        if len(json.dumps(zusammen, ensure_ascii=False)) > PREFS_BYTES:
            return invalide("Die persönlichen Einstellungen sind zu gross geworden.")
        zeilen = [
            z for z in hub.data.get("user_prefs") if not (isinstance(z, dict) and z.get("user") == user.name)
        ]
        zeilen.append({"user": user.name, "prefs": zusammen})
        hub.data.set("user_prefs", zeilen)
        return JSONResponse({"ok": True, "saetze": neu}, headers={"Cache-Control": "no-store"})

    @app.post("/api/haus3d/durchsage/verlauf")
    async def haus3d_durchsage_verlauf(request: Request) -> JSONResponse:
        """Den eigenen Verlauf löschen (Punkt 788). Die Zeilen der anderen bleiben."""
        user = bewohner(request)
        hub.haus3d.durchsage_verlauf_loeschen(user.name)
        return JSONResponse({"ok": True, "verlauf": []}, headers={"Cache-Control": "no-store"})

    @app.post("/api/haus3d/durchsage/einstellung")
    async def haus3d_durchsage_einstellung(request: Request) -> JSONResponse:
        """«Kinder dürfen Durchsagen machen» ein- oder ausschalten (Punkt 788).

        Nur der Besitzer (wer Benutzer verwalten darf), nie das Probierkonto: Der Schalter
        gilt für das ganze Haus, auch für die Durchsage-Kachel der App. Körper
        ``{"kinder": true|false}``."""
        user = bewohner(request)
        if not (user.can(Capability.MANAGE_USERS) and not user.sandbox):
            raise durchsage_recht_fehlt(SATZ_KEIN_RECHT_SCHALTER)
        roh = objekt(await koerper(request, MAX_KOERPER))
        if roh is None or not isinstance(roh.get("kinder"), bool):
            return invalide(SATZ_SCHALTER_FORM)
        hub.haus3d.durchsage_kinder_setzen(roh["kinder"])
        return JSONResponse(
            {"ok": True, "kinder_erlaubt": roh["kinder"]}, headers={"Cache-Control": "no-store"}
        )
