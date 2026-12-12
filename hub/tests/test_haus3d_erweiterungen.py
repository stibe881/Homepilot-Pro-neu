"""Die gemeinsame Grundlage der eigenen Erweiterungen des 3D-Hauses (Punkt 784) - Hub-Seite.

Drei Dinge halten diese Tests fest, und alle drei gelten für Routen und Dateien,
die erst **später** dazukommen:

* Wie eine eigene Brückendatei zum Browser kommt: über eine feste Liste von
  Einzelrouten, nie über einen Pfadparameter oder den ganzen Ordner.
* Wer hereindarf: Jede Route unter ``/api/haus3d/`` verlangt eine Anmeldung,
  ausser den namentlich aufgezählten, und kein Token steht in einer Adresse.
* Welche Statuscodes ein Anwendungsfehler tragen darf: Die Brücke deutet 401
  und 403 hausweit als «Zutritt verloren» und 429 als «gebremst»; ein
  Anwendungsfehler mit diesen Zahlen riefe den Rückzug aus dem ganzen Haus.

Die Tests lesen ``app.routes`` und den Quelltext der Ordner, sie führen keine
Liste der heutigen Routen: Wer eine Route zufügt, fällt von selbst darunter.
"""

from __future__ import annotations

import ast
import re
from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.routing import APIRoute, APIWebSocketRoute

from homepilot.api.routes import haus3d as routen

from .test_haus3d_api import BESITZER, GAST, KIND_ZIMMER, PROBE, auth, laufend

HUB = Path(__file__).resolve().parents[1] / "homepilot"
PAKET = HUB / "haus3d"

#: Die Routen unter ``/api/haus3d/``, die ohne Anmeldung am Kopf offen sind - mit
#: Grund. Eine neue gehört hier bewusst hinein oder gar nicht: Ohne Eintrag
#: verlangt der Routentest eine Anmeldung von ihr.
OFFEN = {
    # Löst einen Einmal-Code ein; der Code ist die Anmeldung. Gehört nicht ins Internet.
    "/api/haus3d/einloesen": "POST",
    # Der WebSocket meldet sich in seiner ersten Nachricht an (kein Token in der Adresse).
    "/api/haus3d/ws": "WEBSOCKET",
}

#: Was ein Anwendungsfehler tragen darf. 401/403 deutet die Brücke als «Zutritt
#: verloren» (``zutrittVerloren``), 429 als «gebremst».
ANWENDUNGSFEHLER = (404, 409, 422)
ZUTRITT_ODER_BREMSE = (401, 403, 429)


@pytest.fixture
def haus(tmp_path):
    with laufend(tmp_path) as paar:
        yield paar


def api_routen(client):
    """Alle Routen unter ``/api/haus3d/`` (rein, testbar)."""
    return [
        route
        for route in client.app.routes
        if getattr(route, "path", "").startswith("/api/haus3d/")
    ]


# ── Die statischen Dateien: eine feste Liste, je eine Einzelroute ───────────


def liste_in_der_bruecke() -> list[str]:
    """Die Namen aus ``ERWEITERUNGEN`` in bruecke.js, je mit ihrem eigenen
    ausgeschriebenen Import (rein, testbar)."""
    text = (PAKET / "bruecke.js").read_text(encoding="utf-8")
    paare = re.findall(r"\['([a-z0-9_]+\.js)', \(\) => import\('\./([a-z0-9_]+\.js)'\)\]", text)
    assert all(name == ziel for name, ziel in paare)
    return [name for name, _ in paare]


def test_die_feste_liste_der_bruecke_und_die_des_hubs_sind_dieselbe():
    """Wer eine Datei in die eine Liste schreibt und die andere vergisst, bekommt
    entweder ein 404 beim Laden (die Brücke fragt, der Hub kennt sie nicht) oder
    eine Route, die nie jemand holt."""
    assert liste_in_der_bruecke() == list(routen.EIGENE_SKRIPTE)


def test_jede_datei_der_liste_liegt_neben_der_bruecke_und_nie_in_neonplan():
    for name in routen.EIGENE_SKRIPTE:
        assert "/" not in name and name.endswith(".js")
        assert (PAKET / name).is_file(), name
        assert not (PAKET / "neonplan" / name).exists(), name


def test_jede_eigene_skriptdatei_im_ordner_steht_in_der_liste():
    """Eine ``.js``-Datei neben der Brücke, die keiner lädt, ist toter Code - und
    eine, die ohne die Liste geladen würde, ein zweiter Ladeweg."""
    dateien = {p.name for p in PAKET.glob("*.js")} - {"bruecke.js"}
    assert dateien == set(routen.EIGENE_SKRIPTE)


def test_die_eigenen_skripte_kommen_ohne_anmeldung_wie_die_bruecke(haus):
    """Die Seite lädt sie, bevor irgendein Token im Spiel ist - und in ihnen steht
    nichts Persönliches (Wächter in test_haus3d_waechter.py)."""
    _, client = haus
    for name in routen.EIGENE_SKRIPTE:
        antwort = client.get(f"/haus3d/{name}")
        assert antwort.status_code == 200, name
        assert antwort.headers["content-type"].startswith("text/javascript"), name
        assert antwort.headers["x-content-type-options"] == "nosniff", name
        assert antwort.headers["cache-control"] == "no-cache", name
        assert antwort.text == (PAKET / name).read_text(encoding="utf-8"), name
        gleich = client.get(
            f"/haus3d/{name}", headers={"If-None-Match": antwort.headers["etag"]}
        )
        assert gleich.status_code == 304, name


@pytest.mark.parametrize(
    "pfad",
    [
        "/haus3d/seite.html",
        "/haus3d/pruefsummen.json",
        "/haus3d/HERKUNFT.md",
        "/haus3d/DRITTE-LIZENZEN.txt",
        "/haus3d/SYMBOLE-LIZENZ.txt",
        "/haus3d/__init__.py",
        "/haus3d/Buehne.js",
        "/haus3d/buehne.js/",
        "/haus3d/buehne.js/x",
        "/haus3d/buehne.JS",
        "/haus3d/%62uehne.js.bak",
        "/haus3d/buehne.js%00.html",
        "/haus3d/beliebig.js",
        "/haus3d/neu.js",
        "/haus3d/",
        "/haus3d/..%2fseite.html",
        "/haus3d/%2e%2e/seite.html",
        "/haus3d/neonplan/",
        "/haus3d/neonplan/../seite.html",
    ],
)
def test_ueber_die_einzelrouten_ist_nur_die_feste_liste_erreichbar(haus, pfad):
    """Aus ``/haus3d/{name}`` könnte man ``seite.html`` ohne ihre Richtlinie,
    ``pruefsummen.json`` oder ``HERKUNFT.md`` holen: darum gibt es keinen
    Pfadparameter und kein Verzeichnis-Listing. Die Seite selbst
    (``/haus3d/``) kommt nur mit ihrer Richtlinie."""
    _, client = haus
    antwort = client.get(pfad)
    if pfad == "/haus3d/":
        assert antwort.status_code == 200
        assert "content-security-policy" in antwort.headers
        return
    assert antwort.status_code in (404, 405, 307), (pfad, antwort.status_code)
    assert "tafel" not in antwort.text, pfad


def test_keine_route_unter_haus3d_nimmt_einen_pfadparameter(haus):
    """Ausser dem Einhängepunkt von NeonPlan selbst (``/haus3d/neonplan``) steht
    unter ``/haus3d`` kein Muster mit ``{…}``: Jeder Name ist ausgeschrieben."""
    _, client = haus
    erwartet = {"/haus3d", "/haus3d/", "/haus3d/bruecke.js", "/haus3d/bruecke.css"} | {
        f"/haus3d/{name}" for name in routen.EIGENE_SKRIPTE
    }
    gefunden = {
        route.path
        for route in client.app.routes
        if getattr(route, "path", "").startswith("/haus3d") and isinstance(route, APIRoute)
    }
    assert gefunden == erwartet
    for route in client.app.routes:
        if getattr(route, "path", "").startswith("/haus3d"):
            assert "{" not in route.path, route.path


def test_im_paket_bleibt_nur_neonplan_ein_ganzer_ordner(haus):
    _, client = haus
    mounts = [
        route.path for route in client.app.routes
        if route.__class__.__name__ == "Mount" and "haus3d" in route.path
    ]
    assert mounts == ["/haus3d/neonplan"]


# ── Wer hereindarf: ALLE Routen unter /api/haus3d/ ──────────────────────────


def test_die_offenen_routen_gibt_es_wirklich_und_keine_weitere(haus):
    """``OFFEN`` ist eine Liste von Namen, kein Muster: Ein veralteter Eintrag
    öffnete eine Tür, die nicht mehr da ist, aber zum Wiedereinbau einlädt."""
    _, client = haus
    vorhanden = {
        route.path: ("WEBSOCKET" if isinstance(route, APIWebSocketRoute) else sorted(route.methods)[0])
        for route in api_routen(client)
    }
    for pfad, art in OFFEN.items():
        assert vorhanden.get(pfad) == art, pfad


def test_jede_route_unter_api_haus3d_verlangt_eine_anmeldung_ausser_den_offenen(haus):
    """Der allgemeine Routentest (Punkt 784): 401 ohne Token, 401 mit einem
    falschen, 401 mit ``?token=`` - auch neben einem richtigen Kopf -, 403 für
    den Gast. Er geht über ``app.routes``; eine neue Route fällt von selbst
    darunter und muss sich anmelden lassen oder namentlich in ``OFFEN``
    stehen."""
    _, client = haus
    geprueft = []
    for route in api_routen(client):
        if route.path in OFFEN:
            continue
        assert isinstance(route, APIRoute), (
            f"{route.path}: eine WebSocket- oder andere Route, die nicht in OFFEN steht. "
            "Ein WebSocket meldet sich in der ersten Nachricht an und gehört namentlich dorthin."
        )
        for methode in sorted(route.methods - {"HEAD", "OPTIONS"}):
            def frage(methode=methode, pfad=route.path, **kopf):
                return client.request(methode, pfad, json={}, **kopf)

            assert frage().status_code == 401, (methode, route.path, "ohne Token")
            assert frage(headers=auth("falsch")).status_code == 401, (methode, route.path, "falsches Token")
            assert frage(params={"token": BESITZER}).status_code == 401, (methode, route.path, "?token=")
            assert frage(params={"token": BESITZER}, headers=auth()).status_code == 401, (
                methode, route.path, "?token= neben dem Kopf"
            )
            assert frage(headers=auth(GAST)).status_code == 403, (methode, route.path, "Gast")
            geprueft.append((methode, route.path))
    # Der Test prüft etwas: die heutigen angemeldeten Routen sind dabei.
    assert ("GET", "/api/haus3d/stand") in geprueft
    assert ("POST", "/api/haus3d/ruf") in geprueft
    assert ("POST", "/api/haus3d/dienst") in geprueft
    assert ("POST", "/api/haus3d/uebergabe") in geprueft


def test_kein_token_in_der_adresse_gilt_auch_fuer_die_offene_einloesung(haus):
    """``einloesen`` steht ohne Anmeldung offen, aber ein ``?token=`` bringt auch
    dort nichts durch: Es gibt kein Konto, das so hereinkäme."""
    _, client = haus
    antwort = client.post("/api/haus3d/einloesen", json={"code": "x"}, params={"token": BESITZER})
    assert antwort.status_code != 200
    assert BESITZER not in antwort.text


# ── Statuscodes: ein Anwendungsfehler ist nie 401, 403 oder 429 ─────────────


#: Wert für einen Status, den der Wächter nicht lesen kann (eine Variable, ein
#: Ausdruck): Er zählt als Fund, damit ein Mensch hinsieht - die Zahl dahinter
#: könnte 401, 403 oder 429 sein.
UNKLAR = -1

#: Die Namen aus ``http.HTTPStatus`` (``HTTPStatus.TOO_MANY_REQUESTS`` -> 429).
STATUS_NAMEN = {status.name: status.value for status in HTTPStatus}


def statuswert(knoten: ast.expr, konstanten: dict[str, int]) -> int:
    """Welche Zahl ein Ausdruck als Status meint (rein, testbar): eine Zahl,
    ``status.HTTP_429_TOO_MANY_REQUESTS``, ``HTTPStatus.FORBIDDEN``, eine
    Konstante des Moduls - sonst ``UNKLAR``."""
    if isinstance(knoten, ast.Constant):
        return knoten.value if isinstance(knoten.value, int) and not isinstance(knoten.value, bool) else 0
    name = knoten.attr if isinstance(knoten, ast.Attribute) else knoten.id if isinstance(knoten, ast.Name) else None
    if name is not None:
        treffer = re.match(r"HTTP_(\d{3})_", name)
        if treffer:
            return int(treffer.group(1))
        if name in STATUS_NAMEN:
            return STATUS_NAMEN[name]
        if isinstance(knoten, ast.Name) and knoten.id in konstanten:
            return konstanten[knoten.id]
    return UNKLAR


def aufrufname(aufruf: ast.Call) -> str:
    funktion = aufruf.func
    return funktion.attr if isinstance(funktion, ast.Attribute) else funktion.id if isinstance(funktion, ast.Name) else ""


def statuszahlen(quelle: str) -> list[tuple[str, int, int]]:
    """Jede Stelle im Quelltext, an der eine Funktion einen Status 401/403/429
    setzt: ``(Funktion, Zeile, Zahl)`` (rein, testbar). ``Zahl`` ist ``UNKLAR``,
    wo der Wächter den Wert nicht lesen kann.

    Gefunden werden, auch in verschachtelten Funktionen (die Funktion ist die
    innerste): ein Schlüsselwort ``status_code=`` oder ``status=`` (an jedem
    Aufruf und Decorator), die Stelle des Status in ``HTTPException(401, …)``
    und ``JSONResponse(x, 429)`` (und allem, was auf ``HTTPException`` oder
    ``Response`` endet), eine Zahl in einem solchen Aufruf und eine Zuweisung an
    ``….status_code``. Als Wert gelten Zahlen, ``status.HTTP_429_…``,
    ``HTTPStatus.FORBIDDEN`` und Konstanten des Moduls (``ZAHL = 429``)."""
    baum = ast.parse(quelle)
    konstanten: dict[str, int] = {}
    for knoten in ast.walk(baum):
        if (
            isinstance(knoten, ast.Assign)
            and isinstance(knoten.value, ast.Constant)
            and isinstance(knoten.value.value, int)
        ):
            for ziel in knoten.targets:
                if isinstance(ziel, ast.Name):
                    konstanten[ziel.id] = knoten.value.value
    gefunden: list[tuple[str, int, int]] = []

    def melde(funktion: str, knoten: ast.expr, wert: int) -> None:
        if wert in ZUTRITT_ODER_BREMSE or wert == UNKLAR:
            gefunden.append((funktion, knoten.lineno, wert))

    def besuche(knoten: ast.AST, funktion: str) -> None:
        for kind in ast.iter_child_nodes(knoten):
            name = funktion
            if isinstance(kind, ast.FunctionDef | ast.AsyncFunctionDef):
                name = kind.name
            if isinstance(kind, ast.keyword) and kind.arg in ("status_code", "status"):
                melde(funktion, kind.value, statuswert(kind.value, konstanten))
            elif isinstance(kind, ast.Call) and aufrufname(kind).endswith(("HTTPException", "Response")):
                # Die Stelle des Status: erstes Argument bei Ausnahmen, zweites bei Antworten.
                stelle = 0 if aufrufname(kind).endswith("HTTPException") else 1
                for index, arg in enumerate(kind.args):
                    wert = statuswert(arg, konstanten)
                    if index == stelle or wert in ZUTRITT_ODER_BREMSE:
                        melde(funktion, arg, wert)
            elif isinstance(kind, ast.Call):
                # Eine Hilfsfunktion der Datei (``_absage(429)``, ``fehler(403, …)``): Sie
                # baut die Antwort selbst, und ihr Name sagt dem Wächter nichts. Eine der
                # drei Zahlen als Argument genügt - eine Variable zählt hier nicht (jeder
                # Aufruf hat welche), die fängt erst das Laufzeitnetz.
                for arg in kind.args:
                    wert = statuswert(arg, konstanten)
                    if wert in ZUTRITT_ODER_BREMSE:
                        melde(funktion, arg, wert)
            elif isinstance(kind, ast.Assign | ast.AnnAssign | ast.AugAssign):
                ziele = kind.targets if isinstance(kind, ast.Assign) else [kind.target]
                if kind.value is not None and any(isinstance(z, ast.Attribute) and z.attr == "status_code" for z in ziele):
                    melde(funktion, kind.value, statuswert(kind.value, konstanten))
            besuche(kind, name)

    besuche(baum, "<Modul>")
    return gefunden


#: Die einzigen Stellen, an denen eine Route 401/403/429 meldet - und warum es
#: dort stimmt: ``bewohner`` ist die Anmeldung selbst (Token in der Adresse -> 401,
#: Gast -> 403), ``haus3d_einloesen`` ist die Bremse gegen Raten von Codes,
#: ``haus3d_kamerabild`` sagt dem Probierkonto «kein Kamerabild» (Punkt 786,
#: Entscheid des Hausherrn: 403 mit dem Satz der übrigen Bildwege). Das ist ein
#: Recht und kein Anwendungsfehler - und die Seite fragt nie danach: Sie liest in
#: ``kameras`` das Feld ``bilder`` und holt für das Probierkonto kein Bild, sonst
#: liesse jeder Abruf die Brücke den Zutritt nachsehen. Eine neue Stelle gehört mit
#: Begründung hierher oder auf 404/409/422.
ERLAUBTE_STELLEN = [
    ("bewohner", 401),
    ("bewohner", 403),
    ("haus3d_einloesen", 429),
    ("haus3d_kamerabild", 403),
    # Das Einrichten der Bildschirme (Punkt 787): die Berechtigung, die der Plan auch verlangt. Die
    # Seite bietet es nur dem an, der es darf (``darf_einrichten`` der Antwort).
    ("haus3d_bildschirme_setzen", 403),
    # Die Durchsage (Punkt 788): ein Recht, kein Anwendungsfehler - Kind ohne Schalter, Ruhezeit
    # übergehen ohne Recht, Ruhezeit einrichten ohne Berechtigung. Die Seite bietet nichts davon an,
    # was ``darf`` der Antwort verneint. Doppeltipp und zu viele Sendungen sind 409, nie 429: Die
    # Brücke liest 429 hausweit als «gebremst» und pausierte das ganze Haus.
    ("durchsage_recht_fehlt", 403),
    # Der Klang (Punkt 789): Sender und Playlists starten nur Erwachsene, die das Radio und
    # Spotify sehen. Ein Recht, kein Anwendungsfehler - die Seite bietet es nie an, wo ``darf``
    # der Antwort es verneint (der Bereich fehlt dann im Blatt).
    ("klang_recht_fehlt", 403),
]


def routenquellen() -> list[Path]:
    return sorted((HUB / "api" / "routes").glob("haus3d*.py")) + sorted(
        (HUB / "core").glob("haus3d*dienst.py")
    )


def test_ein_anwendungsfehler_traegt_nie_401_403_oder_429():
    """Die Brücke deutet 401/403 hausweit als «Zutritt verloren» (sie zieht sich
    zurück und fragt nach dem Zugang) und 429 als «gebremst» (sie pausiert
    alles). Ein Anwendungsfehler der Erweiterungen («keine Kamera dort»,
    «Plan veraltet») mit so einer Zahl würfe das ganze Haus aus dem Tritt.
    Gesucht wird im Quelltext aller Routen- und Dienstdateien des 3D-Hauses,
    auch der später dazukommenden."""
    # Als Liste, nicht als Menge: Eine zweite Stelle in derselben Funktion
    # (ein Anwendungsfehler, der ebenfalls 429 trägt) bliebe sonst unbemerkt.
    gefunden = sorted(
        (funktion, zahl)
        for datei in routenquellen()
        for funktion, _zeile, zahl in statuszahlen(datei.read_text(encoding="utf-8"))
    )
    assert gefunden == sorted(ERLAUBTE_STELLEN), (
        "Neue oder fehlende Stelle mit 401/403/429. Ein Anwendungsfehler ist 404, 409 oder 422; "
        f"gefunden: {gefunden}, erlaubt: {sorted(ERLAUBTE_STELLEN)}"
    )


@pytest.mark.parametrize(
    "quelle",
    [
        "def f():\n    raise HTTPException(status_code=401, detail='x')",
        "def f():\n    return JSONResponse({'x': 1}, status_code=403)",
        "async def g():\n    raise HTTPException(status_code=429, detail='x')",
        "def f():\n    def g():\n        raise HTTPException(status_code=403)\n",
        # Die anderen Schreibweisen: Zahl als Argument, Statusnamen, Konstante, Zuweisung.
        "def f():\n    raise HTTPException(401, 'x')",
        "def f():\n    raise HTTPException(429, detail='x')",
        "def f():\n    return JSONResponse({}, 429)",
        "def f():\n    return Response('x', 403)",
        "def f():\n    raise HTTPException(status.HTTP_403_FORBIDDEN, 'x')",
        "def f():\n    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS)",
        "def f():\n    return JSONResponse({}, status_code=HTTP_401_UNAUTHORIZED)",
        "def f():\n    raise HTTPException(status_code=HTTPStatus.FORBIDDEN)",
        "ZAHL = 429\ndef f():\n    raise HTTPException(status_code=ZAHL)",
        "ZAHL = 403\ndef f():\n    raise HTTPException(ZAHL, 'x')",
        "def f(r):\n    r.status_code = 403",
        "def f(r):\n    r.status_code: int = 429",
        "@router.get('/x', status_code=401)\ndef f():\n    pass",
        # Eine Hilfsfunktion der Datei baut die Antwort: Die Zahl als Argument verrät sie.
        "def f():\n    return _absage(429)",
        "def f():\n    raise _fehler(403, 'x')",
        "ZAHL = 401\ndef f():\n    return _antwort(ZAHL, 'x')",
        "def f():\n    return _antwort('x', status.HTTP_429_TOO_MANY_REQUESTS)",
        # Ein Wert, den der Wächter nicht lesen kann, zählt als Fund: Ein Mensch sieht hin.
        "def f(wert):\n    raise HTTPException(status_code=wert)",
        "def f(wert):\n    raise HTTPException(wert, 'x')",
        "def f(wert):\n    return JSONResponse({}, wert)",
        "def f(r, wert):\n    r.status_code = wert",
    ],
)
def test_der_statuswaechter_erkennt_die_drei_zahlen_in_jeder_schreibweise(quelle):
    assert statuszahlen(quelle) != []


@pytest.mark.parametrize(
    "quelle",
    [
        "def f():\n    raise HTTPException(409, 'x')",
        "def f():\n    return JSONResponse({}, 422)",
        "def f():\n    raise HTTPException(status.HTTP_404_NOT_FOUND, 'x')",
        "def f():\n    raise HTTPException(status_code=status.HTTP_409_CONFLICT)",
        "def f():\n    raise HTTPException(status_code=HTTPStatus.NOT_FOUND)",
        "ZAHL = 422\ndef f():\n    raise HTTPException(status_code=ZAHL)",
        "def f(r):\n    r.status_code = 404",
        # Eine Zahl, die kein Status ist: die Schliess-Nummer eines WebSocket, ein Zähler.
        "async def f(ws):\n    await ws.close(code=1008)",
        "def f():\n    raise RuntimeError(f'Die Route {1} fehlt.')",
        "def f():\n    return JSONResponse({'versuche': 429})",
        "def f():\n    return _absage(409)",
        "def f(wert):\n    return _absage(wert)",
    ],
)
def test_der_statuswaechter_laesst_andere_schreibweisen_der_anwendungscodes_in_ruhe(quelle):
    assert statuszahlen(quelle) == []


@pytest.mark.parametrize("zahl", [400, 404, 409, 413, 422, 500])
def test_der_statuswaechter_laesst_die_anwendungscodes_in_ruhe(zahl):
    assert statuszahlen(f"def f():\n    raise HTTPException(status_code={zahl})") == []


def test_eine_angemeldete_route_antwortet_auf_unsinn_nie_mit_401_403_oder_429(haus):
    """Zur Laufzeit, mit gültigem Konto: kaputter Körper, falsche Art, leere
    Felder, unbekannte Namen. Der Hub antwortet 4xx - aber nie mit den drei
    Zahlen, die die Brücke als Verlust des Zutritts liest."""
    _, client = haus
    koerper = [
        None,
        {},
        [],
        {"msg": 1},
        {"msg": {}},
        {"msg": {"type": "unbekannt/x"}},
        {"msg": {"type": "neonplan3d/gibtesnicht"}},
        {"msg": {"type": 7}},
        {"befehl": "x"},
        {"schritte": "x"},
        {"entity_id": "gibt.es.nicht", "command": "turn_on"},
        {"code": "x"},
    ]
    for route in api_routen(client):
        if route.path in OFFEN or not isinstance(route, APIRoute):
            continue
        for methode in sorted(route.methods - {"HEAD", "OPTIONS", "GET"}):
            for daten in koerper:
                antwort = client.request(methode, route.path, json=daten, headers=auth())
                assert antwort.status_code not in ZUTRITT_ODER_BREMSE, (
                    methode, route.path, daten, antwort.status_code, antwort.text[:120]
                )
            roh = client.request(
                methode, route.path, content=b"{kaputt", headers={**auth(), "Content-Type": "application/json"}
            )
            assert roh.status_code not in ZUTRITT_ODER_BREMSE, (methode, route.path, "kaputter Körper")


def test_der_probierkonto_und_ein_kind_im_zimmer_bekommen_dieselbe_anmeldung(haus):
    """Die Rechte feinerer Art (Raumschranke, Probierkonto) setzen die Funktionen
    selbst durch; die Anmeldung gilt für sie alle gleich: ein Token im Kopf."""
    _, client = haus
    for token in (BESITZER, KIND_ZIMMER, PROBE):
        assert client.get("/api/haus3d/stand", headers=auth(token)).status_code == 200, token


# ── Kein eigener Weg zu den Geräten ─────────────────────────────────────────

#: Was nur die Befehlsroute der Kacheln anfassen darf: Dort sitzen Kindersperre,
#: Raumschranke, Probierkonto und Protokoll. Eine eigene Auflösung des Tokens
#: oder ein direkter Griff an die Integrationen hinge irgendwann hinter dem
#: Original zurück.
VERBOTEN = ("dispatch_command", "by_token", "sessions.identity", "scenes.activate")


def test_keine_routen_und_keine_dienstdatei_des_3d_hauses_greift_an_den_rechten_vorbei():
    """Gilt für ALLE ``api/routes/haus3d*.py`` und ``core/haus3d*dienst.py`` - auch
    die, die erst eine spätere Stufe anlegt (Kamera, Durchsagen, Klang)."""
    dateien = routenquellen()
    assert {d.name for d in dateien} >= {"haus3d.py", "haus3ddienst.py"}
    for datei in dateien:
        text = datei.read_text(encoding="utf-8")
        for wort in VERBOTEN:
            assert wort not in text, f"{datei.name}: {wort}"


def test_der_quellwaechter_findet_ein_verbotenes_wort_wirklich(tmp_path):
    """Gegenprobe: Der Vergleich ist ein einfaches ``in``; er muss rot werden, wenn
    die Datei das Wort trägt."""
    probe = tmp_path / "haus3dkamera.py"
    probe.write_text("hub.integrations.dispatch_command(x)\n", encoding="utf-8")
    assert any(wort in probe.read_text(encoding="utf-8") for wort in VERBOTEN)
