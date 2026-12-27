"""Plex: was gerade läuft - als Karte und als Auslöser."""

from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub
from homepilot.integrations.plex import (
    PlexIntegration,
    benutzer_liste,
    nur_benutzer,
    sessions_lesen,
    zustand,
)

ANTWORT = {
    "MediaContainer": {
        "size": 2,
        "Metadata": [
            {
                "title": "Folge 7",
                "grandparentTitle": "Die Sendung mit der Maus",
                "type": "episode",
                "duration": 1800000,
                "viewOffset": 900000,
                "Player": {"title": "Wohnzimmer TV", "state": "playing"},
                "User": {"title": "Maja"},
            },
            {
                "title": "Heidi",
                "type": "movie",
                "duration": 6000000,
                "viewOffset": 600000,
                "Player": {"title": "iPad", "state": "paused"},
                "User": {"title": "Stefan"},
            },
        ],
    }
}


def test_bei_einer_serie_ist_die_antwort_die_serie():
    """«Folge 7» sagt nichts - die Serie ist die Auskunft."""
    sessions = sessions_lesen(ANTWORT)
    assert sessions[0]["title"] == "Die Sendung mit der Maus – Folge 7"
    assert sessions[0]["progress"] == 50
    assert sessions[1]["title"] == "Heidi"


def test_spielendes_gewinnt_gegen_pausiertes():
    """«playing» ist die Auskunft, an der Abläufe hängen."""
    stand = zustand(sessions_lesen(ANTWORT))
    assert stand["state"] == "playing"
    assert stand["title"] == "Die Sendung mit der Maus – Folge 7"
    assert stand["user"] == "Maja"
    assert stand["sessions"] == 2


def test_stille_ist_idle_und_raeumt_die_felder():
    stand = zustand([])
    assert stand["state"] == "idle"
    # Ausdrücklich None statt weggelassen: Die Registry merged, und ein
    # weggelassener Titel bliebe sonst als alter Titel stehen.
    assert stand["title"] is None
    assert stand["sessions"] == 0


def test_kaputte_antworten_werfen_nicht():
    assert sessions_lesen(None) == []
    assert sessions_lesen({"MediaContainer": {}}) == []
    assert zustand(sessions_lesen({"MediaContainer": {"Metadata": ["quatsch"]}}))[
        "state"
    ] == "idle"


def _zwei_konten():
    return [
        {"title": "Dune", "user": "andre.b44", "player": "TV-Box", "state": "playing", "progress": 73},
        {"title": "Heidi", "user": "Fam.Gross", "player": "SHIELD", "state": "paused", "progress": 10},
    ]


def test_mit_eigenem_konto_meldet_die_kachel_nur_die_eigene_wiedergabe():
    """Der Anlass: Auf dem Server lief «Dune» bei einem fremden Konto, und die
    Kachel im Wohnzimmer meldete es als «läuft»."""
    eigene = nur_benutzer(_zwei_konten(), ["Fam.Gross"])
    stand = zustand(eigene)
    assert stand["title"] == "Heidi"
    assert stand["user"] == "Fam.Gross"
    assert stand["state"] == "paused"
    assert stand["sessions"] == 1


def test_laeuft_nur_ein_fremdes_konto_ist_die_kachel_still():
    fremd = [_zwei_konten()[0]]
    stand = zustand(nur_benutzer(fremd, ["Fam.Gross"]))
    assert stand["state"] == "idle"
    assert stand["title"] is None
    assert stand["sessions"] == 0


def test_ohne_angabe_bleiben_alle_konten_wie_bisher():
    assert nur_benutzer(_zwei_konten(), []) == _zwei_konten()


def test_gross_und_kleinschreibung_des_kontos_zaehlt_nicht():
    assert [s["user"] for s in nur_benutzer(_zwei_konten(), ["fam.gross"])] == ["Fam.Gross"]


def test_eine_sitzung_ohne_konto_gehoert_niemandem():
    ohne = [{"title": "X", "user": "", "player": "", "state": "playing", "progress": None}]
    assert nur_benutzer(ohne, ["Fam.Gross"]) == []


def test_benutzer_aus_der_konfiguration_einzeln_oder_als_liste():
    assert benutzer_liste("Fam.Gross") == ["Fam.Gross"]
    assert benutzer_liste([" Fam.Gross ", "", "Maja"]) == ["Fam.Gross", "Maja"]
    assert benutzer_liste(None) == []
    assert benutzer_liste(5) == []


class _Antwort:
    def __init__(self, payload):
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    def raise_for_status(self):
        return None

    async def json(self, content_type=None):
        return self._payload


class _Sitzung:
    def __init__(self, payload):
        self._payload = payload

    def get(self, _url, headers=None):
        return _Antwort(self._payload)


FREMD_UND_EIGEN = {
    "MediaContainer": {
        "Metadata": [
            {
                "title": "Dune",
                "type": "movie",
                "duration": 100,
                "viewOffset": 73,
                "Player": {"title": "TV-Box", "state": "playing"},
                "User": {"title": "andre.b44"},
            },
            {
                "title": "Heidi",
                "type": "movie",
                "duration": 100,
                "viewOffset": 10,
                "Player": {"title": "SHIELD", "state": "paused"},
                "User": {"title": "Fam.Gross"},
            },
        ]
    }
}


async def _kachel(config):
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[], automations=[]))
    plex = PlexIntegration(hub, {"host": "127.0.0.1", "token": "t", **config})

    async def stille_schleife():
        return None

    # Kein echtes Netz: Die Abfrageschleife bleibt aus, die Antwort kommt von Hand.
    plex._poll_loop = stille_schleife  # type: ignore[method-assign]
    await plex.setup()
    plex._session = _Sitzung(FREMD_UND_EIGEN)  # type: ignore[assignment]
    await plex._refresh()
    return hub, hub.registry.get("plex.server")


async def test_die_kachel_im_betrieb_zeigt_mit_user_nur_das_eigene_konto():
    hub, kachel = await _kachel({"user": "Fam.Gross"})
    try:
        assert kachel.state["title"] == "Heidi"
        assert kachel.state["sessions"] == 1
    finally:
        await hub.stop()


async def test_die_kachel_im_betrieb_nimmt_ohne_user_weiter_alle_konten():
    hub, kachel = await _kachel({})
    try:
        assert kachel.state["title"] == "Dune"
        assert kachel.state["sessions"] == 2
    finally:
        await hub.stop()
