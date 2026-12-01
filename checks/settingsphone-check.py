#!/usr/bin/env python3
"""
settingsphone: the iPhone Settings (screens 52 to 55 and 63 to 65 of the accepted drawing; test rows IP-settings-1 and IP-settings-2),
driven through the control socket.

    python3 checks/settingsphone-check.py                  drive the running iPhone app ($WHOOSH_SOCKET_DIR): the functional cases (IP-settings-1)
    python3 checks/settingsphone-check.py --languages all  the 14 languages in turn: every word read is in that language at once (IP-settings-2)
    python3 checks/settingsphone-check.py --selftest       a stand-in phone, no app: every case clean, then once per MUTANT; exit 0 only when each is red

Prints `N checks, F failed, U not judged` last; exit 1 when F or U is above 0. Expected values come from the design fixture
(docs/design/fixtures/mac-main-sample.json), the catalogue (Sources/Resources/Localizable.xcstrings, with the part's new strings merged
from _captures/settingsphone/new-strings.json until the patch of _captures/settings/outside-owns.patch is applied), the language list of
Sources/Localization/Words.swift and docs/CONSTANTS.md; never from a built screen. The model in this file is the mutation rig only.
No mail account is connected and nothing leaves this machine: the only transport is the local control socket.

The screen's ids (`<surface>.<region>[.<element>...][.<index>]`; a drawn control carries the id of its act):
  rows   iphone-settings.nav | .title | .pages | .find | .sync | .accounts | .account | .notices | .kinds | .swipes | .general | .about
         | .language | .appearance        (.ai and .outside belong to the AI hub page and to the systemsettings check)
  clicks iphone-settings.back | .done | .key.field | .test-appear (test copies only: the home appeared, the word guard) | .find.cancel | .row.<word> | .row.add-account | .accounts.row.<i> | .account.pause | .account.notifications
         | .account.by-kind | .notifications.sound | .notifications.per-account | .account.sign-in | .account.remove | .account.remove.cancel | .account.remove.confirm | .notifications.icon.<choice> | .notifications.kind.<word>[.<weight>]
         | .notifications.badge[.<basis>] | .sync.now | .swipes.<slot>[.<action>] | .swipes.sample.<slot> | .general.emblems | .general.undo[.<n>]
         | .general.quick-start | .language.<code> | .appearance.<id>
  verbs  type <text> (the finder's text, while it is open), fixture reset | sync ok|broken|none, uistate (the screen word)

PICTURES the lead reads (docs/lanes/settings.md "Words for the lead's picture check"): the words on each picture of 52 to 55 and 63 to 65, and the words absent.
"""
import json
import os
import re
import socket
import socketserver
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))

SYNC_RECENT_S = 300   # FALLBACK, not a ledger value: docs/CONSTANTS.md has no SYNC_RECENT_S row yet (listed in docs/lanes/settings.md)
WAIT_S, STEP_S = 5.0, 0.1   # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md): a step waits for the word it wants, up to a ceiling
MAC = "Mac"   # the paired Mac's name: Tests/Unit/WelcomePhoneTests.swift names `settings_sync/devices` == ["Mac"]
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md)"

# The part's 21 new strings in the 14 languages, carried here: a check never reads a file under _captures/ at run time (the lead's build tree is a
# sparse checkout without it). The same text is _captures/settingsphone/new-strings.json, the source of the catalogue patch. Once the patch is
# applied the catalogue holds them and this table is only the fallback.
NEW_STRINGS = json.loads(r'''
{
 "Swipes": {
  "en": "Swipes",
  "fr": "Balayages",
  "es": "Deslizamientos",
  "pt": "Deslizes",
  "de": "Wischen",
  "it": "Swipe",
  "nl": "Veegacties",
  "pl": "Przesunięcia",
  "sv": "Svep",
  "da": "Swipes",
  "nb": "Sveip",
  "fi": "Pyyhkäisyt",
  "ja": "スワイプ",
  "zh-Hans": "滑动"
 },
 "Devices": {
  "en": "Devices",
  "fr": "Appareils",
  "es": "Dispositivos",
  "pt": "Dispositivos",
  "de": "Geräte",
  "it": "Dispositivi",
  "nl": "Apparaten",
  "pl": "Urządzenia",
  "sv": "Enheter",
  "da": "Enheder",
  "nb": "Enheter",
  "fi": "Laitteet",
  "ja": "デバイス",
  "zh-Hans": "设备"
 },
 "About": {
  "en": "About",
  "fr": "À propos",
  "es": "Acerca de",
  "pt": "Sobre",
  "de": "Über",
  "it": "Informazioni",
  "nl": "Over",
  "pl": "Informacje",
  "sv": "Om",
  "da": "Om",
  "nb": "Om",
  "fi": "Tietoja",
  "ja": "情報",
  "zh-Hans": "关于"
 },
 "Find a setting": {
  "en": "Find a setting",
  "fr": "Chercher un réglage",
  "es": "Buscar un ajuste",
  "pt": "Procurar um ajuste",
  "de": "Einstellung suchen",
  "it": "Cerca un'impostazione",
  "nl": "Instelling zoeken",
  "pl": "Znajdź ustawienie",
  "sv": "Sök en inställning",
  "da": "Find en indstilling",
  "nb": "Finn en innstilling",
  "fi": "Hae asetus",
  "ja": "設定を探す",
  "zh-Hans": "查找设置"
 },
 "This iPhone": {
  "en": "This iPhone",
  "fr": "Cet iPhone",
  "es": "Este iPhone",
  "pt": "Este iPhone",
  "de": "Dieses iPhone",
  "it": "Questo iPhone",
  "nl": "Deze iPhone",
  "pl": "Ten iPhone",
  "sv": "Den här iPhonen",
  "da": "Denne iPhone",
  "nb": "Denne iPhonen",
  "fi": "Tämä iPhone",
  "ja": "このiPhone",
  "zh-Hans": "这部 iPhone"
 },
 "Sync now": {
  "en": "Sync now",
  "fr": "Synchroniser maintenant",
  "es": "Sincronizar ahora",
  "pt": "Sincronizar agora",
  "de": "Jetzt synchronisieren",
  "it": "Sincronizza ora",
  "nl": "Nu synchroniseren",
  "pl": "Synchronizuj teraz",
  "sv": "Synka nu",
  "da": "Synkroniser nu",
  "nb": "Synkroniser nå",
  "fi": "Synkronoi nyt",
  "ja": "今すぐ同期",
  "zh-Hans": "立即同步"
 },
 "Remove from this iPhone": {
  "en": "Remove from this iPhone",
  "fr": "Retirer de cet iPhone",
  "es": "Quitar de este iPhone",
  "pt": "Remover deste iPhone",
  "de": "Von diesem iPhone entfernen",
  "it": "Rimuovi da questo iPhone",
  "nl": "Verwijderen van deze iPhone",
  "pl": "Usuń z tego iPhone’a",
  "sv": "Ta bort från den här iPhonen",
  "da": "Fjern fra denne iPhone",
  "nb": "Fjern fra denne iPhonen",
  "fi": "Poista tästä iPhonesta",
  "ja": "このiPhoneから削除",
  "zh-Hans": "从这部 iPhone 移除"
 },
 "Removes %@ from this iPhone, with its mail and its sign-in. Nothing is deleted on the server.": {
  "en": "Removes %@ from this iPhone, with its mail and its sign-in. Nothing is deleted on the server.",
  "fr": "Retire %@ de cet iPhone, avec son courrier et sa connexion. Rien n’est supprimé sur le serveur.",
  "es": "Quita %@ de este iPhone, con su correo y su inicio de sesión. No se borra nada en el servidor.",
  "pt": "Remove %@ deste iPhone, com o correio e o início de sessão. Nada é apagado no servidor.",
  "de": "Entfernt %@ von diesem iPhone, mit Mail und Anmeldung. Auf dem Server wird nichts gelöscht.",
  "it": "Rimuove %@ da questo iPhone, con la posta e l’accesso. Sul server non viene eliminato nulla.",
  "nl": "Verwijdert %@ van deze iPhone, met de mail en de aanmelding. Op de server wordt niets verwijderd.",
  "pl": "Usuwa %@ z tego iPhone’a razem z pocztą i logowaniem. Na serwerze nic nie jest kasowane.",
  "sv": "Tar bort %@ från den här iPhonen, med e-post och inloggning. Inget raderas på servern.",
  "da": "Fjerner %@ fra denne iPhone, med mail og login. Intet slettes på serveren.",
  "nb": "Fjerner %@ fra denne iPhonen, med e-post og pålogging. Ingenting slettes på serveren.",
  "fi": "Poistaa tilin %@ tästä iPhonesta postin ja kirjautumisen kanssa. Palvelimelta ei poisteta mitään.",
  "ja": "%@をこのiPhoneから削除します。メールとサインインも削除されます。サーバー上では何も削除されません。",
  "zh-Hans": "从这部 iPhone 移除 %@,包括其邮件和登录信息。服务器上不会删除任何内容。"
 },
 "%@ not yet sent will be lost.": {
  "en": "%@ not yet sent will be lost.",
  "fr": "%@ non envoyés seront perdus.",
  "es": "%@ sin enviar se perderán.",
  "pt": "%@ por enviar serão perdidos.",
  "de": "%@ noch nicht gesendete gehen verloren.",
  "it": "%@ non ancora inviati andranno persi.",
  "nl": "%@ nog niet verzonden gaan verloren.",
  "pl": "%@ niewysłanych zostanie utraconych.",
  "sv": "%@ osända går förlorade.",
  "da": "%@ endnu ikke sendte går tabt.",
  "nb": "%@ ikke sendte går tapt.",
  "fi": "%@ lähettämätöntä menetetään.",
  "ja": "未送信の%@件は失われます。",
  "zh-Hans": "%@ 封未发送的邮件将丢失。"
 },
 "Breaks through": {
  "en": "Breaks through",
  "fr": "Passe partout",
  "es": "Se impone",
  "pt": "Se destaca",
  "de": "Dringt durch",
  "it": "Ha la precedenza",
  "nl": "Doorbreekt alles",
  "pl": "Przebija się",
  "sv": "Bryter igenom",
  "da": "Bryder igennem",
  "nb": "Bryter gjennom",
  "fi": "Läpäisee kaiken",
  "ja": "最優先で通知",
  "zh-Hans": "强制提醒"
 },
 "Quiet banner": {
  "en": "Quiet banner",
  "fr": "Bannière discrète",
  "es": "Banner discreto",
  "pt": "Faixa discreta",
  "de": "Leises Banner",
  "it": "Banner discreto",
  "nl": "Stille banner",
  "pl": "Cichy baner",
  "sv": "Tyst banner",
  "da": "Stille banner",
  "nb": "Stille banner",
  "fi": "Hiljainen banneri",
  "ja": "控えめなバナー",
  "zh-Hans": "安静横幅"
 },
 "Badge only": {
  "en": "Badge only",
  "fr": "Pastille seule",
  "es": "Solo globo",
  "pt": "Só o emblema",
  "de": "Nur Badge",
  "it": "Solo badge",
  "nl": "Alleen badge",
  "pl": "Tylko plakietka",
  "sv": "Bara märke",
  "da": "Kun badge",
  "nb": "Bare merke",
  "fi": "Vain merkki",
  "ja": "バッジのみ",
  "zh-Hans": "仅角标"
 },
 "Icon on a notice": {
  "en": "Icon on a notice",
  "fr": "Icône sur une notification",
  "es": "Icono en un aviso",
  "pt": "Ícone numa notificação",
  "de": "Symbol in einer Mitteilung",
  "it": "Icona su una notifica",
  "nl": "Pictogram op een melding",
  "pl": "Ikona w powiadomieniu",
  "sv": "Ikon på en avisering",
  "da": "Ikon på en notifikation",
  "nb": "Ikon på et varsel",
  "fi": "Kuvake ilmoituksessa",
  "ja": "通知のアイコン",
  "zh-Hans": "通知上的图标"
 },
 "Account emblem": {
  "en": "Account emblem",
  "fr": "Emblème du compte",
  "es": "Emblema de la cuenta",
  "pt": "Emblema da conta",
  "de": "Account-Emblem",
  "it": "Emblema dell’account",
  "nl": "Accountembleem",
  "pl": "Godło konta",
  "sv": "Kontoemblem",
  "da": "Kontoemblem",
  "nb": "Kontoemblem",
  "fi": "Tilin tunnus",
  "ja": "アカウントのエンブレム",
  "zh-Hans": "账户徽标"
 },
 "App icon": {
  "en": "App icon",
  "fr": "Icône de l’app",
  "es": "Icono de la app",
  "pt": "Ícone do app",
  "de": "App-Symbol",
  "it": "Icona dell’app",
  "nl": "App-icoon",
  "pl": "Ikona aplikacji",
  "sv": "Appikon",
  "da": "App-ikon",
  "nb": "App-ikon",
  "fi": "Sovelluksen kuvake",
  "ja": "アプリアイコン",
  "zh-Hans": "App 图标"
 },
 "the mailbox the mail came to": {
  "en": "the mailbox the mail came to",
  "fr": "la boîte où le courrier est arrivé",
  "es": "el buzón al que llegó el correo",
  "pt": "a caixa onde o correio chegou",
  "de": "das Postfach, in dem die Mail ankam",
  "it": "la casella in cui è arrivata la posta",
  "nl": "de brievenbus waar de mail binnenkwam",
  "pl": "skrzynka, do której przyszła poczta",
  "sv": "brevlådan som mejlet kom till",
  "da": "postkassen, som mailen kom til",
  "nb": "postkassen e-posten kom til",
  "fi": "postilaatikko, johon posti tuli",
  "ja": "メールが届いたメールボックス",
  "zh-Hans": "邮件到达的邮箱"
 },
 "the same for every mail": {
  "en": "the same for every mail",
  "fr": "le même pour tout courrier",
  "es": "el mismo para cada correo",
  "pt": "o mesmo para todo o correio",
  "de": "für jede Mail dasselbe",
  "it": "lo stesso per ogni messaggio",
  "nl": "hetzelfde voor elke mail",
  "pl": "taka sama dla każdej poczty",
  "sv": "samma för all e-post",
  "da": "det samme for al mail",
  "nb": "det samme for all e-post",
  "fi": "sama jokaiselle viestille",
  "ja": "すべてのメールで同じ",
  "zh-Hans": "所有邮件都相同"
 },
 "The badge counts": {
  "en": "The badge counts",
  "fr": "La pastille compte",
  "es": "El globo cuenta",
  "pt": "O emblema conta",
  "de": "Das Badge zählt",
  "it": "Il badge conta",
  "nl": "De badge telt",
  "pl": "Plakietka liczy",
  "sv": "Märket räknar",
  "da": "Badget tæller",
  "nb": "Merket teller",
  "fi": "Merkki laskee",
  "ja": "バッジの数え方",
  "zh-Hans": "角标计数"
 },
 "Try each swipe on this row.": {
  "en": "Try each swipe on this row.",
  "fr": "Essaie chaque balayage sur cette ligne.",
  "es": "Prueba cada deslizamiento en esta fila.",
  "pt": "Experimenta cada deslize nesta linha.",
  "de": "Probiere jedes Wischen an dieser Zeile aus.",
  "it": "Prova ogni swipe su questa riga.",
  "nl": "Probeer elke veegactie op deze rij.",
  "pl": "Wypróbuj każde przesunięcie na tym wierszu.",
  "sv": "Prova varje svep på den här raden.",
  "da": "Prøv hver swipe på denne række.",
  "nb": "Prøv hvert sveip på denne raden.",
  "fi": "Kokeile jokaista pyyhkäisyä tällä rivillä.",
  "ja": "この行で各スワイプを試してください。",
  "zh-Hans": "在这一行试试每种滑动。"
 },
 "By kind": {
  "en": "By kind",
  "fr": "Par type",
  "es": "Por tipo",
  "pt": "Por tipo",
  "de": "Nach Art",
  "it": "Per tipo",
  "nl": "Per soort",
  "pl": "Według rodzaju",
  "sv": "Efter typ",
  "da": "Efter type",
  "nb": "Etter type",
  "fi": "Tyypin mukaan",
  "ja": "種類別",
  "zh-Hans": "按类型"
 },
 "Per account": {
  "en": "Per account",
  "fr": "Par compte",
  "es": "Por cuenta",
  "pt": "Por conta",
  "de": "Pro Account",
  "it": "Per account",
  "nl": "Per account",
  "pl": "Według konta",
  "sv": "Per konto",
  "da": "Pr. konto",
  "nb": "Per konto",
  "fi": "Tilikohtaisesti",
  "ja": "アカウント別",
  "zh-Hans": "按账户"
 },
 "Keeps the account and its mail on this iPhone, stops fetching and sending.": {
  "en": "Keeps the account and its mail on this iPhone, stops fetching and sending.",
  "fr": "Garde le compte et son courrier sur cet iPhone, arrête la récupération et l’envoi.",
  "es": "Mantiene la cuenta y su correo en este iPhone, y detiene la descarga y el envío.",
  "pt": "Mantém a conta e o correio neste iPhone, e para a receção e o envio.",
  "de": "Behält das Konto und seine Mail auf diesem iPhone, stoppt Abruf und Versand.",
  "it": "Mantiene l’account e la posta su questo iPhone, e ferma ricezione e invio.",
  "nl": "Houdt het account en de mail op deze iPhone, en stopt met ophalen en versturen.",
  "pl": "Zachowuje konto i pocztę na tym iPhonie, wstrzymuje pobieranie i wysyłanie.",
  "sv": "Behåller kontot och e-posten på den här iPhonen, men slutar hämta och skicka.",
  "da": "Beholder kontoen og mailen på denne iPhone, men stopper hentning og afsendelse.",
  "nb": "Beholder kontoen og e-posten på denne iPhonen, men stopper henting og sending.",
  "fi": "Säilyttää tilin ja sen postin tällä iPhonella, mutta lopettaa noudon ja lähetyksen.",
  "ja": "アカウントとメールをこのiPhoneに残し、取得と送信を止めます。",
  "zh-Hans": "将账户及其邮件保留在这部 iPhone 上,停止收取和发送。"
 },
 "Servers and sign-in": {
  "en": "Servers and sign-in",
  "fr": "Serveurs et connexion",
  "es": "Servidores e inicio de sesión",
  "pt": "Servidores e início de sessão",
  "de": "Server und Anmeldung",
  "it": "Server e accesso",
  "nl": "Servers en aanmelding",
  "pl": "Serwery i logowanie",
  "sv": "Servrar och inloggning",
  "da": "Servere og login",
  "nb": "Tjenere og pålogging",
  "fi": "Palvelimet ja kirjautuminen",
  "ja": "サーバーとサインイン",
  "zh-Hans": "服务器和登录"
 }
}
''')

# Every file this check opens at run time. All are tracked outside _captures/ (`git ls-files` lists each), so a sparse build tree that holds the
# app's sources holds them. A missing one is NOT JUDGED naming the file, never a Python error.
INPUT_FILES = ["Sources/Resources/Localizable.xcstrings", "Sources/Localization/Words.swift", "docs/CONSTANTS.md",
               "docs/design/fixtures/mac-main-sample.json", "journeys/lib/fixture.py", "Sources/Features/SettingsPhone/SettingsPhoneClicks.swift",
               "Sources/Features/SettingsPhone/SettingsPhoneKit.swift", "Sources/Features/SettingsPhone/SettingsPhoneNotificationsPage.swift",
               "Sources/Features/SettingsPhone/SettingsPhoneAppIcon.swift", "Sources/Features/SettingsPhone/SettingsPhoneSwipesPage.swift",
               "Sources/Design/WhooshSpacing.swift"]
INPUT_ERROR = ""


def missing_inputs(root):
    return [f for f in INPUT_FILES if not os.path.isfile(os.path.join(root, *f.split("/")))]


FX, FAILING_ACCOUNT = {"accounts": []}, ""
REAL_CATALOGUE, LANGS = {}, []
UNDO_DEFAULT, UNDO_MIN, UNDO_MAX = 10, 5, 30
_gone = missing_inputs(ROOT)
if _gone:
    INPUT_ERROR = "missing input file(s) under %s: %s" % (ROOT, ", ".join(_gone))
else:
    try:
        from lib.fixture import FX, FAILING_ACCOUNT  # noqa: E402
        with open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8") as _f:
            REAL_CATALOGUE = json.load(_f)["strings"]
        with open(os.path.join(ROOT, "Sources", "Localization", "Words.swift"), encoding="utf-8") as _f:
            LANGS = re.findall(r'\("([A-Za-z-]+)", "([^"]+)"\)', _f.read().split("public static let languages", 1)[1].split("= [", 1)[1].split("]", 1)[0])
        with open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8") as _f:
            _m = re.search(r"UNDO_SEND_DEFAULT_S · MIN · MAX \| (\d+) · (\d+) · (\d+)", _f.read())
        if _m:
            UNDO_DEFAULT, UNDO_MIN, UNDO_MAX = (int(_m.group(i)) for i in (1, 2, 3))
    except (OSError, ImportError, KeyError, ValueError, IndexError) as _e:
        INPUT_ERROR = "an input file could not be read (%s: %s)" % (type(_e).__name__, _e)
CHOICES = [("system", "System")] + LANGS
CODES = [c for c, _n in LANGS]
UNDO_CHOICES = list(range(UNDO_MIN, UNDO_MAX + 1, UNDO_MIN))


def word(key, code="en", catalogue=None):
    """The catalogue's text for `key` in language `code`: the real catalogue first, then the part's new strings (until the patch lands)."""
    if code in ("system", "en"):
        return key
    cat = REAL_CATALOGUE if catalogue is None else catalogue
    if key in cat:
        return cat[key]["localizations"][code]["stringUnit"]["value"]
    return NEW_STRINGS[key][code]


def has_word(key):
    """True when the key is the real catalogue's or one of the part's own new strings; the other parts' keys (the swipe slots' names) are theirs."""
    return key in REAL_CATALOGUE or key in NEW_STRINGS


def pending_keys(catalogue=None):
    """The part's new keys that the catalogue (or a copy of it) does not hold yet, or holds without all 14 languages."""
    cat = REAL_CATALOGUE if catalogue is None else catalogue
    out = []
    for k in NEW_STRINGS:
        loc = cat.get(k, {}).get("localizations", {})
        if any(c not in loc for c in CODES):
            out.append(k)
    return out


def fill(text, *args):
    """%@ and %lld in order, as Words.format does."""
    it = iter(args)
    return re.sub(r"%@|%lld", lambda _m: str(next(it)), text)


def mac_order(accounts):
    """The Mac's Accounts pane order: groups in order of first appearance, the ungrouped last, the file's order inside each."""
    groups = []
    for a in accounts:
        if a.get("group") and a["group"] not in groups:
            groups.append(a["group"])
    return [a for g in groups for a in accounts if a.get("group") == g] + [a for a in accounts if not a.get("group")]


EXPECTED = mac_order(FX["accounts"])
HOME = [("accounts", "mail", "Accounts"), ("notifications", "mail", "Notifications"), ("decisions", "ai", "Decisions"), ("agents", "ai", "AI and agents"),
        ("replies", "ai", "Replies"), ("search", "ai", "Search"), ("swipes", "ai", "Swipes"), ("sync", "general", "Devices"),
        ("general", "general", "General"), ("about", "general", "About")]
DOORS = ["decisions", "agents", "replies", "search"]
PAGE_ROWS = [h for h in HOME if h[0] not in DOORS and h[0] != "notifications"]   # unit N1b: Notifications opens the iPhone's Settings
STYLES = ["Breaks through", "Quiet banner", "Badge only", "Nothing"]
WEIGHTS = ["breaks-through", "quiet-banner", "badge-only", "nothing"]
KINDS = [("vip", "VIPs"), ("needs_reply", "Needs Reply"), ("primary", "Primary"), ("updates", "Updates"), ("promotions", "Promotions, Social"),
         ("sign_in_codes", "Sign-in codes")]   # the engine's own words (core/crates/contracts/src/notch_alerts.rs notch_kind_word)
SLOTS = [("right-short", "Right, short", "archive"), ("right-long", "Right, long", "read"), ("left-short", "Left, short", "snooze"), ("left-long", "Left, long", "label")]
PROVIDER_WORD = {"Google": "Gmail", "Microsoft": "Outlook.com", "iCloud": "iCloud", "Fastmail": "Fastmail"}
ACTIONS = {"archive": "Mark done", "snooze": "Snooze", "pin": "Pin", "read": "Mark unread", "label": "Label"}
DONE_WORD = {"archive": "Marked done", "snooze": "Snoozed", "pin": "Pinned", "read": "Marked read", "label": "Label"}
APPEARANCES = ["auto", "light", "dark"]
ICONS = ["account-emblem", "app-icon"]


class Unreadable(Exception):
    """A read or an action failed: the check that needed it is not judged."""



# FL3 (the lead, 30 Nov): the requests go through journeys/lib/ctl.py's client: a reply still owed by a request that timed out is read
# and dropped before the next request (or the next request is refused), so no reply is ever read as another request's. Imported at
# the first connect, not with the file: a check copied alone into a tree with no journeys/ still starts (and says what it misses).
def _ctl():
    """journeys/lib/ctl.py, imported once at the first use."""
    if "lib.ctl" not in sys.modules:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "journeys"))
        import lib.ctl  # noqa: F401
    return sys.modules["lib.ctl"]

class Rig:
    """Control-socket client (docs/CONTROL-SOCKET.md). One JSON line out, one back."""

    def __init__(self, sock_dir):
        self.path = os.path.join(sock_dir, "whoosh.sock") if sock_dir else ""
        self.s, self.buf = None, b""

    def connect(self):
        if not self.path or not os.path.exists(self.path):
            raise Unreadable("no phone app socket at %r (run it under scripts/iphone-rig.sh: WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 %s)"
                             % (self.path, "checks/settingsphone-check.py"))
        ctl = _ctl()
        try:
            self.c = ctl.Ctl(os.path.dirname(self.path)).connect()   # FL3: journeys/lib/ctl.py's client, its 5 s limit
        except ctl.CouldNotDrive as e:
            raise OSError(str(e))   # a refused connect stays an OSError, as the socket's own was
        self.s = self.c.sock   # the same socket: what closed it before (a self-test, a relaunch) closes it still
        return self

    def send(self, verb, *args):
        """FL3: journeys/lib/ctl.py's Ctl.send (the same line protocol, the same limits, the same words); its Unreadable is this check's."""
        try:
            return self.c.send(verb, *args)
        except _ctl().Unreadable as e:
            raise Unreadable(str(e))

    def click(self, ax):
        return self.send("click", ax)

    def fixture(self, *args):
        return self.send("fixture", *args)

    def rows(self, ax):
        return self.send("rows", ax).get("rows", [])

    def one(self, ax):
        got = self.rows(ax)
        if len(got) != 1:
            raise Unreadable("rows %s: wanted one row, got %d" % (ax, len(got)))
        return got[0]

    def surface(self):
        return str(self.send("uistate").get("state", {}).get("surface", ""))


CEILING = [WAIT_S]   # the stand-in's run shortens it: a model answers at once, so a wrong answer needs no 5 s wait


def until(fn, want, ceiling=None):
    """Reads `fn` until it answers `want`, up to a ceiling (a word follows a tap by 0.1 s or more under load); the last read is returned."""
    end, got = time.time() + (CEILING[0] if ceiling is None else ceiling), None
    while True:
        got = fn()
        if got == want or time.time() > end:
            return got
        time.sleep(STEP_S)


CHECKS = []   # (name, mutant key, mutation words, fn)


def check(name, mutant, words):
    def deco(fn):
        CHECKS.append((name, mutant, words, fn))
        return fn
    return deco


def run_checks(rig, only=None):
    out = []
    for name, _m, _w, fn in CHECKS:
        if only and not only(name):
            continue
        try:
            got, want = fn(rig)
            out.append((name, "pass" if got == want else "fail", "expected %r, got %r" % (want, got)))
        except Unreadable as e:
            out.append((name, "unjudged", str(e)))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            out.append((name, "fail", "reply shape: %s %s" % (type(e).__name__, e)))
    return out


def summary(res):
    f = sum(1 for r in res if r[1] == "fail")
    u = sum(1 for r in res if r[1] == "unjudged")
    return "%d checks, %d failed, %d not judged" % (len(res), f, u), f, u


# ---- helpers every case starts from ---------------------------------------------------------------------------------------------

def leave_welcome(r):
    """A check run with the welcome up cannot pop a screen: say so with the remedy, never read a wrong screen."""
    try:
        surface = r.surface()
    except Unreadable:
        return
    if "welcome" in surface:
        raise Unreadable(REMEDY_WELCOME)


def open_settings(r):
    """Settings from the Mailboxes foot (the app launches on the inbox, which carries no Settings door: go back to Mailboxes first)."""
    try:
        r.click("iphone-mailboxes.settings")
    except Unreadable:
        r.click("iphone-inbox.back")
        r.click("iphone-mailboxes.settings")


def home(r):
    """The screen open on its home list, every page closed, the finder closed."""
    leave_welcome(r)
    if not r.one("iphone-settings.nav").get("open"):
        r.fixture("reset")
        open_settings(r)
    if r.one("iphone-settings.find").get("open"):
        r.click("iphone-settings.find.cancel")
    for _ in range(6):
        if r.one("iphone-settings.nav")["depth"] == 0:
            return
        r.click("iphone-settings.back")
    raise Unreadable("Back does not return to the home list")


def on_page(r, page):
    home(r)
    r.click("iphone-settings.row.%s" % page)
    if until(lambda: r.one("iphone-settings.nav")["page"], page) != page:
        raise Unreadable("the row %s did not open its page" % page)


def account_row(r):
    """The account page's row, or an empty one when the page shows no account (a removed account leaves nothing on it)."""
    rows = r.rows("iphone-settings.account")
    return rows[0] if rows else {}


def account_page(r, index):
    on_page(r, "accounts")
    r.click("iphone-settings.accounts.row.%d" % index)
    until(lambda: r.one("iphone-settings.nav")["page"], "account")


def restore(r):
    """Every setting a case moved goes back; the app is left as the next case finds it."""
    for ax in ("iphone-settings.language.system", "iphone-settings.appearance.auto"):
        try:
            r.click(ax)
        except Unreadable:
            pass
    try:
        r.fixture("reset")
    except Unreadable:
        pass


# ---- IP-settings-1: the functional cases ----------------------------------------------------------------------------------------

@check("home-groups", "extra-row", "a Shortcuts row appears on the home list: the phone has no Shortcuts and no Notch pane")
def _(r):
    home(r)
    rows = r.rows("iphone-settings.pages")
    return [(p["id"], p["group"], p["title"]) for p in rows], [(i, g, t) for i, g, t in HOME]


@check("home-doors-and-pages-open", "row-inert", "the Swipes row opens nothing")
def _(r):
    got = []
    for pid, _g, _t in PAGE_ROWS:
        home(r)
        r.click("iphone-settings.row.%s" % pid)
        got.append((pid, until(lambda: r.one("iphone-settings.nav")["page"], pid)))
    for pid in DOORS:
        home(r)
        r.click("iphone-settings.row.%s" % pid)
        got.append((pid, until(lambda: r.one("iphone-settings.nav")["open"], False)))
    return got, [(p, p) for p, _g, _t in PAGE_ROWS] + [(p, False) for p in DOORS]


# ---- unit N1b: the Notifications page went with the owner's rule of 29 Nov 09:53; one line opens Whoosh's page in the iPhone's Settings (the systemsettings check holds that page)

@check("notifications-line-opens-iphone-settings", "notifications-line-inert", "the Notifications line on the home list opens nothing")
def _(r):
    home(r)
    row = [p for p in r.rows("iphone-settings.pages") if p["id"] == "notifications"][0]
    calls = r.one("iphone-settings.outside")["calls"]
    r.click("iphone-settings.row.notifications")
    after = until(lambda: r.one("iphone-settings.outside")["calls"], calls + 1)
    return (row["title"], row["value"], after, r.one("iphone-settings.outside")["url"], r.one("iphone-settings.nav")["page"]), \
        (word("Notifications"), word("iPhone Settings"), calls + 1, "app-settings:", "home")


@check("account-by-kind-opens-iphone-settings", "bykind-inert", "the Notifications line on the account page opens nothing")
def _(r):
    account_page(r, 0)
    a = account_row(r)
    calls = r.one("iphone-settings.outside")["calls"]
    r.click("iphone-settings.account.by-kind")
    after = until(lambda: r.one("iphone-settings.outside")["calls"], calls + 1)
    return (a["by_kind_title"], after), (word("Notifications"), calls + 1)


@check("finder-filters", "find-no-filter", "the field opens a finder that keeps every row whatever is typed")
def _(r):
    home(r)
    r.click("iphone-settings.key.field")
    opened = until(lambda: r.one("iphone-settings.find")["open"], True)
    r.send("type", "swi")
    some = until(lambda: r.one("iphone-settings.find")["kept"], "swipes")
    r.send("type", "zzz")
    none = until(lambda: r.one("iphone-settings.find")["none"], word("No setting matches that."))
    r.click("iphone-settings.find.cancel")
    shut = r.one("iphone-settings.find")
    return (opened, some, none, shut["open"], shut["count"]), (True, "swipes", word("No setting matches that."), False, len(HOME))


@check("finder-field-opens", "find-inert", "the field's key does nothing")
def _(r):
    home(r)
    r.click("iphone-settings.key.field")
    got = until(lambda: r.one("iphone-settings.find")["open"], True)
    r.click("iphone-settings.find.cancel")
    return got, True


@check("late-appear-keeps-the-word", "appear-unguarded", "a late appear of the home takes the screen word from the AI screen over it")
def _(r):
    home(r)
    r.click("iphone-settings.row.decisions")
    until(lambda: r.surface(), "iphone-settings-ai")
    before = r.surface()
    r.click("iphone-settings.test-appear")
    after = r.surface()
    restore(r)
    return (before, after), ("iphone-settings-ai", "iphone-settings-ai")


@check("reset-clears-the-screen-state", "reset-keeps-state", "after `fixture reset` the open choice, edit mode, finder text and page are still there")
def _(r):
    on_page(r, "swipes")
    r.click("iphone-settings.swipes.right-short")
    spoiled = until(lambda: r.one("iphone-settings.nav")["open_choice"], "right-short")
    r.fixture("reset")
    leave_welcome(r)
    open_settings(r)
    n = r.one("iphone-settings.nav")
    r.click("iphone-settings.row.accounts")
    page = until(lambda: r.one("iphone-settings.nav")["page"], "accounts")
    restore(r)
    return (spoiled, n["depth"], n["open_choice"], n["editing"], n["query"], n["finding"], page), ("right-short", 0, "", False, "", False, "accounts")


@check("reset-puts-appearance-and-language-back", "reset-keeps-choices", "after `fixture reset` Dark and the picked language are still in force for the next screen")
def _(r):
    on_page(r, "appearance")
    r.click("iphone-settings.appearance.dark")
    r.click("iphone-settings.language.fr")
    r.fixture("reset")
    leave_welcome(r)
    open_settings(r)
    r.click("iphone-settings.row.appearance")
    look = until(lambda: [a["id"] for a in r.rows("iphone-settings.appearance") if a["on"]], ["auto"])
    r.click("iphone-settings.back")
    r.click("iphone-settings.row.language")
    lang = until(lambda: [g["code"] for g in r.rows("iphone-settings.language") if g["on"]], ["system"])
    restore(r)
    return (look, lang), (["auto"], ["system"])


@check("back-and-done", "back-inert", "Back stays on the page")
def _(r):
    home(r)
    r.click("iphone-settings.row.swipes")
    r.click("iphone-settings.back")
    page = until(lambda: r.one("iphone-settings.nav")["page"], "home")
    r.click("iphone-settings.done")
    shut = until(lambda: r.one("iphone-settings.nav")["open"], False)
    return (page, shut), ("home", False)


@check("done-closes", "done-inert", "Done leaves the screen open")
def _(r):
    home(r)
    r.click("iphone-settings.done")
    return until(lambda: r.one("iphone-settings.nav")["open"], False), False


@check("accounts-listed", "accounts-missing", "the last account is missing from the list")
def _(r):
    on_page(r, "accounts")
    got = [g for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    return [(g["id"], g["name"], g["address"]) for g in got], [(a["id"], a["name"], a["address"]) for a in EXPECTED]


@check("accounts-order-and-state", "accounts-order", "the list is in the file's order, not the Mac's grouped order")
def _(r):
    on_page(r, "accounts")
    got = [g for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    return [g["id"] for g in got], [a["id"] for a in EXPECTED]


@check("failing-account-in-words", "failing-unmarked", "an account shows no state at the right of its line (the Mac's words: Connected, Needs sign-in)")
def _(r):
    on_page(r, "accounts")
    got = [g for g in r.rows("iphone-settings.accounts") if g.get("failing")]
    healthy = [g["state"] for g in r.rows("iphone-settings.accounts") if g.get("failing") is False and g.get("id")]
    return ([(g["id"], g["state"], g["mark_attention"]) for g in got], set(healthy)), ([(FAILING_ACCOUNT, word("Needs sign-in"), True)], {word("Connected")})


def until_nonzero(r):
    """The notices row once the two boxes have been measured (a draw follows the page's appearance by a frame)."""
    until(lambda: r.one("iphone-settings.notices")["tile_h"] > 0 and r.one("iphone-settings.notices")["icon_card_h"] > 0, True)
    return r.one("iphone-settings.notices")


def until_key(r, key):
    """The notices row's measured number once the screen drew it (a draw follows the page's appearance by a frame)."""
    until(lambda: r.one("iphone-settings.notices").get(key, 0) != 0, True)
    return r.one("iphone-settings.notices").get(key, 0)


def engine_verb(r, verb, account):
    """`fixture fail-account|reauth <id>`: the app's sync-status event for one account. An app that does not know the verb is NOT JUDGED naming it."""
    try:
        r.fixture(verb, account)
    except Unreadable as e:
        raise Unreadable("the app does not serve `fixture %s <id>` (it lands from lane/root 4dcd79c06): %s" % (verb, e))


def healthy_account():
    """An account that is healthy at start: the first of the Mac's order that is not the failing one."""
    return next(a["id"] for a in EXPECTED if a["id"] != FAILING_ACCOUNT)


@check("accounts-follow-the-engine-live", "row-never-rereads", "a sign-in refused or made while the screen is open leaves the row as it was until the screen is reopened")
def _(r):
    h = healthy_account()
    on_page(r, "accounts")
    row = lambda i: [g for g in r.rows("iphone-settings.accounts") if g.get("id") == i][0]
    start = row(h)["failing"]
    engine_verb(r, "fail-account", h)   # the engine's sync-status event; no tap on the screen
    failed = until(lambda: (row(h)["failing"], row(h)["state"]), (True, word("Needs sign-in")))
    old_ok = until(lambda: row(FAILING_ACCOUNT)["failing"], False)   # the account that was failing turns healthy
    engine_verb(r, "reauth", h)
    healed = until(lambda: row(h)["failing"], False)
    restore(r)
    return (start, failed, old_ok, healed), (False, (True, word("Needs sign-in")), False, False)


@check("account-page-account-follows-the-engine-live", "row-never-rereads", "the open account page keeps its old state after the engine refused or made the sign-in")
def _(r):
    h = healthy_account()
    on_page(r, "accounts")
    ids = [g["id"] for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    account_page(r, ids.index(h))
    start = account_row(r).get("failing")
    engine_verb(r, "fail-account", h)
    failed = until(lambda: (account_row(r).get("failing"), account_row(r).get("sign_in_offered"), account_row(r).get("state")),
                   (True, True, word("Sign in again")))
    engine_verb(r, "reauth", h)
    healed = until(lambda: (account_row(r).get("failing"), account_row(r).get("sign_in_offered")), (False, False))
    restore(r)
    return (start, failed, healed), (False, (True, True, word("Sign in again")), (False, False))


@check("account-page-opens", "account-inert", "a row of the list opens nothing")
def _(r):
    account_page(r, 1)
    a = account_row(r)
    return (a.get("id"), a.get("name"), a.get("address")), (EXPECTED[1]["id"], EXPECTED[1]["name"], EXPECTED[1]["address"])


@check("account-sign-in-again", "signin-inert", "Sign in again changes nothing: the account still needs one")
def _(r):
    on_page(r, "accounts")
    index = [g["id"] for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")].index(FAILING_ACCOUNT)
    account_page(r, index)
    before = r.one("iphone-settings.account")["failing"]
    r.click("iphone-settings.account.sign-in")
    after = until(lambda: r.one("iphone-settings.account")["failing"], False)
    restore(r)
    return (before, after), (True, False)


@check("account-pause-and-banners", "toggle-inert", "the Pause syncing switch does nothing")
def _(r):
    account_page(r, 0)
    a0 = r.one("iphone-settings.account")
    r.click("iphone-settings.account.pause")
    r.click("iphone-settings.account.notifications")
    until(lambda: r.one("iphone-settings.account")["paused"], not a0["paused"])
    a1 = r.one("iphone-settings.account")
    restore(r)
    return (a1["paused"], a1["banners"]), (not a0["paused"], not a0["banners"])


@check("add-account-opens-the-flow", "add-inert", "Add account does nothing: no add-account screen opens")
def _(r):
    on_page(r, "accounts")
    row = [g for g in r.rows("iphone-settings.accounts") if g["ax"] == "iphone-settings.row.add-account"][0]
    if not row["offered"]:
        raise Unreadable("the add-account screen (iphone-add-account) is not registered: it lands with the quick start part's merge")
    r.click("iphone-settings.row.add-account")
    got = until(lambda: [g for g in r.rows("iphone-settings.accounts") if g["ax"] == "iphone-settings.row.add-account"][0]["calls"], row["calls"] + 1)
    left = r.rows("iphone-settings.nav")[0]["open"] is False
    restore(r)
    return (got, left), (row["calls"] + 1, True)


@check("remove-asks-first-and-names-it", "remove-no-review", "Remove from this iPhone removes the account at once, with no review")
def _(r):
    account_page(r, 2)
    a = account_row(r)
    r.click("iphone-settings.account.remove")
    row = account_row(r)
    rev = row.get("reviewing")
    r.click("iphone-settings.account.remove.cancel")
    kept = account_row(r).get("reviewing")
    restore(r)
    want_line = fill(word("Removes %@ from this iPhone, with its mail and its sign-in. Nothing is deleted on the server."), a["name"])
    return (rev, row.get("review_name"), str(row.get("review_line", "")).startswith(want_line), kept, row.get("remove_title")), \
           (True, "%s · %s" % (a["name"], a["address"]), True, False, word("Remove from this iPhone"))


@check("remove-leaves-nothing-before-confirm", "cancel-removes", "Cancel removes the account anyway")
def _(r):
    account_page(r, 2)
    a = account_row(r)
    r.click("iphone-settings.account.remove")
    until(lambda: account_row(r).get("reviewing"), True)
    r.click("iphone-settings.account.remove.cancel")
    r.click("iphone-settings.back")
    ids = [g["id"] for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    restore(r)
    return a["id"] in ids, True


@check("remove-confirm-removes-and-steps-back", "confirm-inert", "Remove in the review does nothing: the account stays")
def _(r):
    account_page(r, 2)
    a = account_row(r)
    r.click("iphone-settings.account.remove")
    r.click("iphone-settings.account.remove.confirm")
    page = until(lambda: r.one("iphone-settings.nav")["page"], "accounts")
    ids = [g["id"] for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    restore(r)
    return (page, a["id"] in ids), ("accounts", False)


@check("remove-says-this-iphone", "review-says-mac", "the review says the account goes from 'this Mac'")
def _(r):
    account_page(r, 3)
    r.click("iphone-settings.account.remove")
    until(lambda: account_row(r).get("reviewing"), True)
    line = str(account_row(r).get("review_line", ""))
    r.click("iphone-settings.account.remove.cancel")
    restore(r)
    return ("this iPhone" in line, "Mac" in line), (True, False)


@check("devices-words-and-sync-now", "sync-now-inert", "Sync now does nothing")
def _(r):
    on_page(r, "sync")
    r.fixture("sync", "ok")
    s = r.one("iphone-settings.sync")
    before = s["retries"]
    r.click("iphone-settings.sync.now")
    after = until(lambda: r.one("iphone-settings.sync")["retries"], before + 1)
    restore(r)
    return (s["paired"], s["line"], s["device"], after), (True, fill(word("In sync with %@"), s["device"]), MAC, before + 1)


@check("devices-time-recent", "stale-time", "the last sync time is older than SYNC_RECENT_S")
def _(r):
    on_page(r, "sync")
    r.fixture("sync", "ok")
    age = r.one("iphone-settings.sync")["age_s"]
    return 0 <= age < SYNC_RECENT_S, True


@check("devices-failure-says-why", "no-why", "a failed sync gives no reason")
def _(r):
    on_page(r, "sync")
    r.fixture("sync", "broken")
    s = r.one("iphone-settings.sync")
    restore(r)
    return len(s["reason"]) > 0 and not s["line"].startswith(word("In sync with %@").split("%@")[0]), True


@check("devices-ok-has-no-retry", "retry-in-sync", "a sync that went well offers Retry")
def _(r):
    # PR4 (the lead, 30 Nov): the sync row's `retry` is the failing state alone (SettingsPhoneSync.swift:15, served by SettingsPhoneProbe.swift:47)
    on_page(r, "sync")
    r.fixture("sync", "ok")
    s = r.one("iphone-settings.sync")
    restore(r)
    return s["retry"], False


@check("devices-no-mac-says-so", "unpaired-names-a-mac", "with no Mac paired the page still names a Mac and offers Sync now")
def _(r):
    on_page(r, "sync")
    r.fixture("sync", "none")   # the test engine's unpaired phone (lane/root b4379124a): devices [], no last sync, no error
    s = r.one("iphone-settings.sync")
    restore(r)
    return (s["paired"], s["line"], s["device"], s["sync_now"]), (False, word("No Mac is paired yet"), "", False)


@check("home-devices-value-follows-pairing", "home-names-mac-unpaired", "with no Mac paired the Devices row on the home still reads a Mac's name")
def _(r):
    home(r)
    r.fixture("sync", "none")
    none = [p for p in r.rows("iphone-settings.pages") if p["id"] == "sync"][0]["value"]
    r.fixture("sync", "paired")
    paired = [p for p in r.rows("iphone-settings.pages") if p["id"] == "sync"][0]["value"]
    restore(r)
    return (none, paired), ("", MAC)


@check("home-ai-values-name-no-mac-unpaired", "ai-names-mac-unpaired", "with no Mac paired a door's value on the home says Mac (the settingsai part's words)")
def _(r):
    home(r)
    r.fixture("sync", "none")
    vals = [(p["id"], p["value"]) for p in r.rows("iphone-settings.pages") if p.get("door")]
    restore(r)
    return [i for i, v in vals if "Mac" in v], []


@check("swipes-four-slots", "slots-three", "the Left, long slot is missing")
def _(r):
    on_page(r, "swipes")
    rows = [s for s in r.rows("iphone-settings.swipes") if s.get("slot")]
    return [(s["slot"], s["title"], s["action"]) for s in rows], [(k, word(t), a) for k, t, a in SLOTS]


def swipe_state(r, slot):
    """The act a slot runs, read from the swipes part's own probe (`iphone-swipe-row.acts`), not from this screen's rows."""
    return [x["action"] for x in r.rows("iphone-swipe-row.acts") if x["slot"] == slot][0]


@check("swipes-pick-is-the-inboxes", "swipe-own-store", "a pick in Settings is not the inbox's: the inbox still swipes the old act")
def _(r):
    on_page(r, "swipes")
    r.click("iphone-settings.swipes.right-short")
    r.click("iphone-settings.swipes.right-short.pin")
    a = until(lambda: [s for s in r.rows("iphone-settings.swipes") if s.get("slot") == "right-short"][0]["action"], "pin")
    inbox = until(lambda: swipe_state(r, "right-short"), "pin")
    r.click("iphone-settings.swipes.right-short")
    r.click("iphone-settings.swipes.right-short.archive")
    until(lambda: swipe_state(r, "right-short"), "archive")
    restore(r)
    return (a, inbox), ("pin", "pin")


@check("swipes-sample-row-tried", "sample-silent", "a swipe on the sample row says nothing about the act that ran")
def _(r):
    on_page(r, "swipes")
    sample = [s for s in r.rows("iphone-settings.swipes") if s["ax"] == "iphone-settings.swipes.sample"][0]
    if not sample["present"]:
        raise Unreadable("the inbox has no mail: the sample row has nothing to show")
    r.click("iphone-settings.swipes.sample.right-short")
    a = until(lambda: [s for s in r.rows("iphone-settings.swipes") if s["ax"] == "iphone-settings.swipes.sample"][0]["tried"], word(DONE_WORD["archive"]))
    r.click("iphone-settings.swipes.sample.left-short")
    b = until(lambda: [s for s in r.rows("iphone-settings.swipes") if s["ax"] == "iphone-settings.swipes.sample"][0]["tried"], word(DONE_WORD["snooze"]))
    return (a, b, sample["note"]), (word(DONE_WORD["archive"]), word(DONE_WORD["snooze"]), word("Try each swipe on this row."))


@check("general-emblems-and-undo", "general-inert", "the emblems switch and the undo choice do nothing")
def _(r):
    on_page(r, "general")
    g0 = r.one("iphone-settings.general")
    r.click("iphone-settings.general.emblems")
    emb = until(lambda: r.one("iphone-settings.general")["emblems"], not g0["emblems"])
    r.click("iphone-settings.general.undo")
    r.click("iphone-settings.general.undo.%d" % UNDO_CHOICES[-1])
    undo = until(lambda: r.one("iphone-settings.general")["undo"], UNDO_CHOICES[-1])
    r.click("iphone-settings.general.emblems")
    r.click("iphone-settings.general.undo")
    r.click("iphone-settings.general.undo.%d" % g0["undo"])
    until(lambda: r.one("iphone-settings.general")["undo"], g0["undo"])
    return (emb, undo, g0["undo_choices"]), (not g0["emblems"], UNDO_CHOICES[-1], ",".join(str(n) for n in UNDO_CHOICES))


@check("language-fourteen", "lang-missing-pt", "Português is missing from the language list")
def _(r):
    on_page(r, "language")
    got = r.rows("iphone-settings.language")
    return [(g["code"], g["name"]) for g in got], CHOICES


@check("language-every-row-taps", "lang-one-inert", "the Japanese row does nothing")
def _(r):
    on_page(r, "language")
    got = []
    try:
        for code, _name in CHOICES:
            r.click("iphone-settings.language.%s" % code)
            got.append((code, until(lambda: [g["code"] for g in r.rows("iphone-settings.language") if g["on"]], [code])))
    finally:
        restore(r)
    return got, [(c, [c]) for c, _n in CHOICES]


@check("appearance-every-row-taps", "appearance-dark-inert", "the Dark row does nothing")
def _(r):
    on_page(r, "appearance")
    got = []
    try:
        for a in APPEARANCES:
            r.click("iphone-settings.appearance.%s" % a)
            got.append((a, until(lambda: [x["id"] for x in r.rows("iphone-settings.appearance") if x["on"]], [a])))
    finally:
        restore(r)
    return got, [(a, [a]) for a in APPEARANCES]


@check("about-says-the-version", "about-empty", "About shows no version")
def _(r):
    on_page(r, "about")
    a = r.one("iphone-settings.about")
    return (a["title"], bool(a["version"]), a["words"] == fill(word("Version %@"), a["version"])), (word("About"), True, True)


@check("account-signature-saved", "signature-inert", "Save does nothing: the signature read back is the old text")
def _(r):
    account_page(r, 0)
    a0 = account_row(r)
    r.click("iphone-settings.account.signature")
    r.send("type", " Best")
    typed = until(lambda: account_row(r).get("signature_draft"), a0["signature"] + " Best")
    r.click("iphone-settings.account.signature.save")
    saved = until(lambda: account_row(r).get("signature"), a0["signature"] + " Best")
    restore(r)
    return (typed, saved, a0["signature_title"]), (a0["signature"] + " Best", a0["signature"] + " Best", word("Signature"))


@check("accounts-reorder", "reorder-inert", "a move key does nothing: the order read back is unchanged")
def _(r):
    on_page(r, "accounts")
    rows = [g for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")]
    i = next(k for k in range(len(rows) - 1) if rows[k]["group"] == rows[k + 1]["group"])
    r.click("iphone-settings.accounts.edit")
    editing = until(lambda: [g for g in r.rows("iphone-settings.accounts") if g["ax"] == "iphone-settings.row.add-account"][0]["editing"], True)
    r.click("iphone-settings.accounts.row.%d.down" % i)
    want = [x["id"] for x in rows]
    want[i], want[i + 1] = want[i + 1], want[i]
    got = until(lambda: [g["id"] for g in r.rows("iphone-settings.accounts") if g["ax"].startswith("iphone-settings.accounts.row.")], want)
    r.click("iphone-settings.accounts.edit")
    restore(r)
    return (editing, got), (True, want)


@check("account-colour-choice", "colour-inert", "a colour dot of the account page changes nothing: the colour read back is the old one")
def _(r):
    account_page(r, 0)
    a = account_row(r)
    other = next(c for c in a["colours"] if c != a["colour"])
    r.click("iphone-settings.account.colour." + other.lstrip("#"))
    now = until(lambda: account_row(r).get("colour"), other)
    restore(r)
    return (a["colour"] in a["colours"], len(a["colours"]) >= 2, now), (True, True, other)


@check("account-servers-block", "servers-missing", "the account page has no Servers and sign-in group with the provider and the state")
def _(r):
    account_page(r, 0)
    a = account_row(r)
    return (a.get("servers_title"), a.get("servers_line")), (word("Servers and sign-in"), word("Gmail") + " \u00b7 " + word("Connected"))


@check("account-back-link-names-accounts", "top-back-settings", "the account page's back link reads Settings, the page it did not come from")
def _(r):
    account_page(r, 0)
    name = account_row(r).get("top_back")
    r.click("iphone-settings.account.top-back")
    page = until(lambda: r.one("iphone-settings.nav")["page"], "accounts")
    return (name, page), (word("Accounts"), "accounts")


# The board's boxes (brand.css `.sty` and `.icoch`): a style tile is 85 high with its word, an icon card 109; read from the screen's own measures.
DRAWN_TILE_H, DRAWN_CARD_H, BOX_TOL = 85.0, 109.0, 8.0


@check("two-line-rows-centres", "centres-wide", "a name stands more than 18 over its second line (drawn: 18, within 1)")
def _(r):
    on_page(r, "accounts")
    a = until_key(r, "two_line_centres")
    on_page(r, "sync")
    d = until_key(r, "two_line_centres")
    return (abs(a - 18.0) <= 1.0, abs(d - 18.0) <= 1.0), (True, True)


@check("account-page-cards-fit-the-content-width", "cards-wide", "the account page's cards run wider than the content width (the head line widens the column)")
def _(r):
    account_page(r, 0)
    n = until_key(r, "head_h")
    row = r.one("iphone-settings.notices")
    # the card runs from the column's left edge plus the gutter to its right edge minus the gutter, read against the column's own box (the drawn 16 to 386 on a 402 screen)
    ok_r = abs(row["head_right"] - row["content_right"]) <= 0.5
    ok_l = abs(row["head_left"] - row["content_left"]) <= 0.5
    seen = "head %.1f to %.1f, content %.1f to %.1f (points, in the page column's own space)" % (row["head_left"], row["head_right"], row["content_left"], row["content_right"])
    return ((ok_r, ok_l) if ok_r and ok_l else (ok_r, ok_l, seen)), (True, True)


@check("account-page-long-identity-still-fits", "long-wide", "a long account name and address push the head card past the content width")
def _(r):
    account_page(r, 0)
    until_key(r, "head_h")
    row = r.one("iphone-settings.notices")
    return (row["long_fits"], row["head_right"] <= row["content_right"] + 0.5), (True, True)


@check("account-head-card-box", "head-high", "the account page's head card starts 4 high or is shorter than drawn (73)")
def _(r):
    account_page(r, 0)
    n = until_key(r, "head_h")
    return (abs(n - 73.0) <= 1.5), True


@check("devices-lines-carry-signs", "devices-no-signs", "the device lines have no sign tile at their start")
def _(r):
    on_page(r, "sync")
    r.fixture("sync", "paired")
    s = r.one("iphone-settings.sync")
    r.fixture("sync", "none")
    n = r.one("iphone-settings.sync")
    restore(r)
    return (bool(s["this_symbol"]), bool(s["mac_symbol"]), bool(n["this_symbol"]), n["mac_symbol"]), (True, True, True, "")


@check("no-mac-sentence-on-the-phone", "accounts-footer-says-mac", "the Accounts page still says accounts come from a Mac")
def _(r):
    on_page(r, "accounts")
    row = [g for g in r.rows("iphone-settings.accounts") if g["ax"] == "iphone-settings.row.add-account"][0]
    spoken = [row["title"], row.get("empty", ""), str(r.one("iphone-settings.nav").get("page"))]
    return any("Mac" in s for s in spoken), False


@check("quick-start-show-again", "showagain-clears-flag", "Show again sets the seen flag to false")
def _(r):
    on_page(r, "general")
    g0 = r.one("iphone-settings.general")
    r.click("iphone-settings.general.quick-start")
    until(lambda: r.one("iphone-settings.general")["quick_calls"], g0["quick_calls"] + 1)
    g1 = r.one("iphone-settings.general")
    shown = until(lambda: "welcome" in r.surface(), True)
    seen = r.one("iphone-settings.general")["quick_seen"]
    restore(r)
    return (g1["quick_calls"], shown, seen, g1["quick_title"], g1["quick_word"]), \
           (g0["quick_calls"] + 1, True, g0["quick_seen"], word("Quick start"), word("Show again"))


# ---- IP-settings-2: the 14 languages -------------------------------------------------------------------------------------------

def words_on_screen(r):
    """Every (english key, the text the screen speaks now) the probe rows carry. A composed phrase is its parts joined as the app joins them."""
    out = [("Settings", r.one("iphone-settings.title")["text"])]
    pages = {p["id"]: p["title"] for p in r.rows("iphone-settings.pages")}
    out += [(t, pages[i]) for i, _g, t in HOME]
    sw = r.rows("iphone-settings.swipes")
    slots = [s for s in sw if s.get("slot")]
    out += [(t, s["title"]) for (_k, t, _a), s in zip(SLOTS, slots)]
    out += [(ACTIONS[s["action"]], s["action_title"]) for s in slots]
    out += [("Try each swipe on this row.", [s for s in sw if s["ax"] == "iphone-settings.swipes.sample"][0]["note"])]
    g = r.one("iphone-settings.general")
    out += [("Show account emblems", g["emblems_title"]), ("Quick start", g["quick_title"]), ("Show again", g["quick_word"])]
    out += [("Find a setting", r.one("iphone-settings.find")["placeholder"]), ("About", r.one("iphone-settings.about")["title"])]
    out += [("Add account", [x for x in r.rows("iphone-settings.accounts") if x["ax"] == "iphone-settings.row.add-account"][0]["title"])]
    return out


def wanted(key, code):
    """What the catalogue says the screen must read: the key in that language; the kind of promotions is two catalogue words joined."""
    if key == "Promotions, Social":
        return "%s, %s" % (word("Promotions", code), word("Social", code))
    return word(key, code)


def languages_case(r, codes):
    """After each switch, every word read is that language's text of its catalogue key, at once: one word of another language, or an English
    fallback, is a failure naming the language, the key and what the screen said. A key no catalogue holds yet (the swipes part's slot names) is
    the other part's: it is counted apart, never judged here."""
    leave_welcome(r)
    r.fixture("reset")
    bad, seen = [], 0
    try:
        for code in codes:
            r.click("iphone-settings.language.%s" % code)
            until(lambda: r.one("iphone-settings.title")["text"], word("Settings", code))
            for key, spoken in words_on_screen(r):
                if key != "Promotions, Social" and not has_word(key):
                    continue
                seen += 1
                want = wanted(key, code)
                if spoken != want:
                    bad.append("%s: %r says %r, wanted %r" % (code, key, spoken, want))
    finally:
        restore(r)
    return (bad[:12], seen > 0), ([], True)


# ---- the mutation rig: a model of the design, and each way it can be wrong -----------------------------------------------------

class Model:
    """What the screen must do, as the socket sees it. `mut` is the set of mutations in force (empty = the design)."""

    def __init__(self, mut):
        self.mut = mut
        self.open, self.stack, self.surface = True, [], "iphone-settings"
        self.lang, self.pick, self.look = "en", "system", "auto"
        self.sync, self.retries = "ok", 0
        self.accts = [dict(a) for a in mac_order(FX["accounts"])]
        self.account = ""
        self.reviewing = ""
        self.failing = {FAILING_ACCOUNT}
        self.paused, self.banners = set(), {a["id"] for a in FX["accounts"]}
        self.finding, self.query = False, ""
        self.icon, self.badge = "account-emblem", "needs-reply"
        self.sound = True
        self.weights = {w: "breaks-through" for w, _t in KINDS}
        self.choice = ""
        self.swipes = {k: a for k, _t, a in SLOTS}
        self.tried = ""
        self.emblems, self.undo = True, UNDO_DEFAULT
        self.quick_calls, self.quick_seen = 0, True
        self.add_calls = 0
        self.outside_calls, self.outside_url = 0, ""
        self.colour = {a["id"]: a["colour"] for a in FX["accounts"]}
        self.frozen = set()
        self.stale = set()
        self.editing, self.sigfocus, self.sigdraft = False, False, None
        self.sig = {a["id"]: "Regards" for a in FX["accounts"]}

    def has(self, k):
        return k in self.mut

    def W(self, key):
        """The word in the language in force; the German gap is one catalogue cell left out (the English text answers)."""
        if self.lang == "en":
            return key
        if (self.has("de-gap") and self.lang == "de" and key == "Swipes") or not has_word(key):
            return key
        return word(key, self.lang)

    # ---- verbs
    def handle(self, verb, args):
        if verb == "rows":
            name = args[0].replace("iphone-settings.", "").replace(".", "_").replace("iphone-swipe-row_acts", "inboxswipes")
            fn = getattr(self, "rows_" + name, None)
            if fn is None:
                return {"ok": False, "error": "no rows %s" % args[0]}
            return {"ok": True, "rows": fn()}
        if verb == "click":
            return self.click(args[0])
        if verb == "type":
            if self.finding:
                self.query += args[0]
            elif self.sigfocus:
                self.sigdraft = (self.sig[self.account] if self.sigdraft is None else self.sigdraft) + args[0]
            return {"ok": True}
        if verb == "fixture":
            return self.fixture(args)
        if verb == "uistate":
            return {"ok": True, "state": {"surface": self.surface}}
        return {"ok": False, "error": "unknown verb %s %s" % (verb, args)}

    def fixture(self, a):
        if a[:1] == ["reset"]:
            keep = (self.stack, self.choice) if "reset-keeps-state" in self.mut else None
            kept = (self.look, self.lang, self.pick) if "reset-keeps-choices" in self.mut else None
            self.__init__(self.mut)
            if keep:
                self.stack, self.choice = keep
            if kept:
                self.look, self.lang, self.pick = kept
            return {"ok": True}
        if a[:1] == ["reauth"] and len(a) == 2:
            self.failing.discard(a[1])
            return {"ok": True}
        if a[:1] == ["fail-account"] and "no-fail-verb" in self.mut:
            return {"ok": False, "error": "unknown fixture %s" % a}
        if a[:1] == ["fail-account"] and len(a) == 2:
            if a[1] not in self.ids():
                return {"ok": False, "error": "no account %s in the test engine" % a[1]}
            self.failing = {a[1]}   # one failing account at a time: the one that was failing turns healthy
            return {"ok": True}
        if a[:1] == ["sync"] and a[1:2] in (["broken"], ["ok"], ["none"], ["paired"]):
            self.sync = "ok" if a[1] == "paired" else a[1]
            return {"ok": True}
        return {"ok": False, "error": "unknown fixture %s" % a}

    def palette(self, own):
        seen = []
        for a in self.accts:
            if a["colour"] not in seen:
                seen.append(a["colour"])
        return ([self.colour[own]] + [c for c in seen if c != self.colour[own]])[:6]

    def shown_failing(self):
        """The failing set the screen draws: live, frozen at open (row-never-rereads), or live for a refusal but stale after a sign-in (row-misses-reauth)."""
        if self.has("row-never-rereads"):
            return self.frozen
        if self.has("row-misses-reauth"):
            self.stale |= self.failing
            return self.stale
        return self.failing

    def ids(self):
        return [a["id"] for a in self.accts]

    def click(self, ax):
        m, p = self.mut, ax.replace("iphone-settings.", "")
        ok = {"ok": True}
        if ax == "iphone-mailboxes.settings":
            self.open, self.stack, self.surface = True, [], "iphone-settings"
        elif ax == "iphone-inbox.back":
            self.surface = "iphone-mailboxes"
        elif p == "test-appear":
            if "appear-unguarded" in m:
                self.surface = "iphone-settings"
        elif p == "back":
            if "back-inert" not in m and self.stack:
                self.stack.pop()
            self.choice = ""
        elif p == "done":
            if "done-inert" not in m:
                self.open, self.stack, self.surface = False, [], "iphone-mailboxes"
        elif p == "key.field":
            if "find-inert" not in m:
                self.finding, self.stack = True, []
        elif p == "find.cancel":
            self.finding, self.query = False, ""
        elif p == "row.add-account":
            self.add_calls += 1
            if "add-inert" not in m:
                self.surface, self.open = "iphone-add-account", False
        elif p.startswith("row."):
            w = p[4:]
            self.frozen = set(self.failing)
            if w in DOORS:
                if "row-inert" not in m or w != "swipes":
                    self.open, self.surface = False, "iphone-settings-ai"
            elif w == "notifications":
                if "notifications-line-inert" not in m:
                    self.outside_calls, self.outside_url = self.outside_calls + 1, "app-settings:"
            elif w in [h[0] for h in HOME] + ["language", "appearance"]:
                if not (w == "swipes" and "row-inert" in m):
                    self.stack.append(w)
            else:
                return {"ok": False, "error": "no such control %s" % ax}
        elif p.startswith("accounts.row.") and p.count(".") == 2:
            i = int(p.rsplit(".", 1)[1])
            if i >= len(self.accts):
                return {"ok": False, "error": "no such control %s" % ax}
            if "account-inert" not in m:
                self.account = self.accts[i]["id"]
                self.stack.append("account")
        elif p == "account.signature":
            self.sigfocus = True
        elif p == "account.signature.save":
            if "signature-inert" not in m and self.sigdraft is not None:
                self.sig[self.account], self.sigdraft = self.sigdraft, None
        elif p == "accounts.edit":
            self.editing = not self.editing
        elif p.startswith("accounts.row.") and p.rsplit(".", 1)[1] in ("up", "down"):
            i = int(p.split(".")[2])
            j = i + (1 if p.endswith("down") else -1)
            if "reorder-inert" not in m and 0 <= j < len(self.accts) and self.accts[i].get("group") == self.accts[j].get("group"):
                self.accts[i], self.accts[j] = self.accts[j], self.accts[i]
        elif p == "account.pause" or p == "account.notifications":
            if "toggle-inert" not in m:
                s = self.paused if p.endswith("pause") else self.banners
                s.symmetric_difference_update({self.account})
        elif p == "account.sign-in":
            if "signin-inert" not in m:
                self.failing.discard(self.account)
        elif p == "account.remove":
            if "remove-no-review" in m:
                self.accts = [a for a in self.accts if a["id"] != self.account]
                if self.stack:
                    self.stack.pop()
            else:
                self.reviewing = self.account
        elif p == "account.remove.cancel":
            if "cancel-removes" in m:
                self.accts = [a for a in self.accts if a["id"] != self.reviewing]
            self.reviewing = ""
        elif p == "account.remove.confirm":
            if "confirm-inert" not in m:
                self.accts = [a for a in self.accts if a["id"] != self.reviewing]
                self.reviewing = ""
                if self.stack:
                    self.stack.pop()
        elif p.startswith("account.colour."):
            if "colour-inert" not in m:
                self.colour[self.account] = "#" + p.rsplit(".", 1)[1]
        elif p == "account.top-back":
            if self.stack:
                self.stack.pop()
        elif p == "account.by-kind":
            if "bykind-inert" not in m:
                self.outside_calls, self.outside_url = self.outside_calls + 1, "app-settings:"
        elif p == "sync.now":
            if self.sync == "none":
                return {"ok": False, "error": "no such control"}
            if "sync-now-inert" not in m:
                self.retries += 1
        elif p.startswith("swipes.sample."):
            slot = p.split(".")[2]
            if "sample-silent" not in m:
                self.tried = DONE_WORD[self.swipes[slot]]
        elif p.startswith("swipes."):
            parts = p.split(".")
            if len(parts) == 2:
                self.choice = "" if self.choice == parts[1] else parts[1]
            else:
                if "swipe-pick-inert" not in m:
                    self.swipes[parts[1]] = parts[2]
                self.choice = ""
        elif p == "general.emblems":
            if "general-inert" not in m:
                self.emblems = not self.emblems
        elif p == "general.undo":
            self.choice = "" if self.choice == "undo" else "undo"
        elif p.startswith("general.undo."):
            if "general-inert" not in m:
                self.undo = int(p.rsplit(".", 1)[1])
            self.choice = ""
        elif p == "general.quick-start":
            self.quick_calls += 1
            self.open, self.surface = False, "iphone-welcome-accounts"
            if "showagain-clears-flag" in m:
                self.quick_seen = False
        elif p.startswith("language."):
            code = p[9:]
            if code not in [c for c, _n in CHOICES]:
                return {"ok": False, "error": "no such control"}
            if "lang-one-inert" not in m or code != "ja":
                self.pick, self.lang = code, ("en" if code == "system" else code)
        elif p.startswith("appearance."):
            a = p[11:]
            if a not in APPEARANCES:
                return {"ok": False, "error": "no such control"}
            if "appearance-dark-inert" not in m or a != "dark":
                self.look = a
        else:
            return {"ok": False, "error": "no such control %s" % ax}
        return ok

    # ---- rows
    def rows_nav(self):
        return [{"ax": "iphone-settings.nav", "page": self.stack[-1] if self.stack else "home", "depth": len(self.stack), "open": self.open, "open_choice": self.choice, "editing": self.editing, "query": self.query, "finding": self.finding}]

    def rows_title(self):
        return [{"ax": "iphone-settings.title", "text": self.W("Settings")}]

    def rows_pages(self):
        home = [h for h in HOME] + ([("shortcuts", "general", "Shortcuts")] if self.has("extra-row") else [])
        paired = self.sync != "none"
        def value(i):
            if i == "sync":
                return MAC if (paired or self.has("home-names-mac-unpaired")) else ""
            if i == "decisions":
                return "My Mac decides" if (paired or self.has("ai-names-mac-unpaired")) else ""
            if i == "notifications":
                return self.W("iPhone Settings")
            return ""
        return [{"ax": "iphone-settings.row." + i, "id": i, "group": g, "title": self.W(t), "value": value(i), "door": i in DOORS} for i, g, t in home]

    def rows_find(self):
        kept = [i for i, _g, t in HOME if not self.finding or self.query == "" or self.query.lower() in self.W(t).lower() or self.has("find-no-filter")]
        return [{"ax": "iphone-settings.find", "open": self.finding, "query": self.query, "kept": ",".join(kept), "count": len(kept),
                 "none": self.W("No setting matches that.") if not kept else "", "placeholder": self.W("Find a setting")}]

    def rows_sync(self):
        paired = self.sync != "none"
        line = (self.W("No Mac is paired yet") if not paired else
                (self.W("Not in sync with %@").replace("%@", MAC) if self.sync == "broken" else fill(self.W("In sync with %@"), MAC)))
        if not paired and self.has("unpaired-names-a-mac"):
            line, paired = fill(self.W("In sync with %@"), MAC), False
        return [{"ax": "iphone-settings.sync", "line": line, "device": MAC if paired or self.has("unpaired-names-a-mac") else "",
                 "age_s": 99999.0 if self.has("stale-time") else 42.0, "paired": paired,
                 "reason": "" if (self.sync != "broken" or self.has("no-why")) else "iCloud did not answer.", "retries": self.retries,
                 "retry": self.sync == "broken" or self.has("retry-in-sync"),
                 "sync_now": paired or self.has("unpaired-names-a-mac"),
                 "this_symbol": "" if self.has("devices-no-signs") else "iphone", "mac_symbol": "" if (self.has("devices-no-signs") or not paired) else "laptopcomputer"}]

    def rows_accounts(self):
        accts = list(FX["accounts"]) if self.has("accounts-order") else self.accts
        accts = accts[:-1] if self.has("accounts-missing") else accts
        out = []
        for i, a in enumerate(accts):
            fail = a["id"] in self.shown_failing()
            out.append({"ax": "iphone-settings.accounts.row.%d" % i, "id": a["id"], "name": a["name"], "address": a["address"], "group": a.get("group") or "", "failing": fail,
                        "state": ("Synced" if self.has("state-third-line") else (self.W("Needs sign-in") if fail else self.W("Connected"))), "mark_attention": fail and "failing-unmarked" not in self.mut})
        out.append({"ax": "iphone-settings.row.add-account", "title": self.W("Add account"), "offered": True, "calls": self.add_calls,
                    "empty": "", "count": len(self.accts), "editing": self.editing})
        if self.has("accounts-footer-says-mac"):
            out[-1]["empty"] = "Accounts come from your Mac."
        return out

    def rows_account(self):
        a = next((x for x in self.accts if x["id"] == self.account), None)
        if a is None:
            return []
        row = {"ax": "iphone-settings.account", "id": a["id"], "name": a["name"], "address": a["address"], "failing": a["id"] in self.shown_failing(),
               "state": self.W("Sign in again") if a["id"] in self.shown_failing() else "",
               "sign_in_offered": a["id"] in self.shown_failing(), "paused": a["id"] in self.paused, "banners": a["id"] in self.banners, "remove_title": self.W("Remove from this iPhone"),
               "reviewing": self.reviewing == a["id"], "colour": self.colour[a["id"]], "colours": self.palette(a["id"]),
               "servers_title": "" if self.has("servers-missing") else self.W("Servers and sign-in"),
               "servers_line": "" if self.has("servers-missing") else self.W(PROVIDER_WORD.get(a.get("provider"), "Other mail (IMAP)")) + " \u00b7 " + self.W("Needs sign-in" if a["id"] in self.shown_failing() else "Connected"),
               "top_back": self.W("Settings") if self.has("top-back-settings") else self.W("Accounts"), "signature": self.sig[a["id"]],
               "signature_draft": self.sigdraft if (self.sigdraft is not None and self.account == a["id"]) else "", "signature_title": self.W("Signature"), "by_kind_title": self.W("Notifications"), "by_kind_value": self.W("By kind")}
        if self.reviewing == a["id"]:
            sentence = self.W("Removes %@ from this iPhone, with its mail and its sign-in. Nothing is deleted on the server.")
            if self.has("review-says-mac"):
                sentence = sentence.replace("iPhone", "Mac")
            row["review_name"] = ("%s" % a["name"] if self.has("review-no-name") else "%s · %s" % (a["name"], a["address"]))
            row["review_line"] = sentence.replace("%@", a["name"])
        return [row]

    def rows_notices(self):
        # unit N1b: the row keeps the measures the account and devices pages' cases read (SettingsPhoneBoxes); the page's own words went with it
        return [{"ax": "iphone-settings.notices", "two_line_centres": 22.0 if self.has("centres-wide") else 18.0, "head_left": 16.0, "head_right": 392.7 if self.has("cards-wide") else 386.0, "content_left": 16.0, "content_right": 386.0, "long_fits": not self.has("long-wide"), "head_h": 60.0 if self.has("head-high") else 73.0}]

    def rows_outside(self):
        return [{"ax": "iphone-settings.outside", "calls": self.outside_calls, "url": self.outside_url}]

    def rows_swipes(self):
        slots = SLOTS[:-1] if self.has("slots-three") else SLOTS
        out = [{"ax": "iphone-settings.swipes." + k, "slot": k, "title": self.W(t), "action": self.swipes[k], "action_title": self.W(ACTIONS[self.swipes[k]]),
                "open": self.choice == k} for k, t, _a in slots]
        out.append({"ax": "iphone-settings.swipes.sample", "present": True, "tried": self.tried, "note": self.W("Try each swipe on this row.")})
        return out

    def rows_inboxswipes(self):
        store = self.swipes["right-short"]
        if self.has("swipe-own-store"):
            store = "archive"
        return [{"ax": "iphone-swipe-row.acts.%s" % k, "slot": k, "action": (store if k == "right-short" else a)} for k, a in self.swipes.items()]

    def rows_general(self):
        return [{"ax": "iphone-settings.general", "emblems": self.emblems, "emblems_title": self.W("Show account emblems"), "undo": self.undo,
                 "undo_choices": ",".join(str(n) for n in UNDO_CHOICES), "quick_title": self.W("Quick start"), "quick_word": self.W("Show again"),
                 "quick_calls": self.quick_calls, "quick_seen": self.quick_seen}]

    def rows_about(self):
        v = "" if self.has("about-empty") else "1.0 (1)"
        return [{"ax": "iphone-settings.about", "title": self.W("About"), "version": v, "words": fill(self.W("Version %@"), v)}]

    def rows_language(self):
        return [{"ax": "iphone-settings.language." + c, "code": c, "name": n, "on": c == self.pick}
                for c, n in CHOICES if not (c == "pt" and self.has("lang-missing-pt"))]

    def rows_appearance(self):
        return [{"ax": "iphone-settings.appearance." + a, "id": a, "on": a == self.look} for a in APPEARANCES]


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            try:
                req = json.loads(line.decode())
                rep = self.server.model.handle(req["verb"], req.get("args", []))
            except Exception as e:  # a model bug must show as a refused request
                rep = {"ok": False, "error": "model: %s" % e}
            self.wfile.write((json.dumps(rep) + "\n").encode())


class _S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def with_fake(model, fn):
    d = tempfile.mkdtemp(prefix="sphfake")
    srv = _S(os.path.join(d, "whoosh.sock"), _H)
    srv.model = model
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = None
    try:
        r = Rig(d).connect()
        return fn(r)
    finally:
        if r is not None and r.s is not None:
            r.s.close()   # on every path: an open connection keeps its handler thread, and server_close() joins it for ever
        srv.shutdown()
        srv.server_close()
        for n in os.listdir(d):
            os.unlink(os.path.join(d, n))
        os.rmdir(d)


# ---- the source half: the part's new strings are in the catalogue -----------------------------------------------------------------

def source_cases(catalogue=None):
    """The part's 21 new strings stand in the catalogue in all 14 languages (the patch of _captures/settings/outside-owns.patch adds them)."""
    missing = pending_keys(catalogue)
    return [("catalogue-holds-the-new-strings", "fail" if missing else "pass",
             "missing or short of a language: %s (apply _captures/settings/outside-owns.patch)" % ", ".join(missing[:6]) if missing else "19 keys in 14 languages")]


CLICKS_SWIFT = os.path.join(ROOT, "Sources", "Features", "SettingsPhone", "SettingsPhoneClicks.swift")
DOOR = "iphone-settings.test-appear"


def door_case(text=None):
    """A real copy registers no test door: the id stands only inside `if SettingsPhoneState.testCopy { ... }`, never in the base list."""
    if text is None:
        with open(CLICKS_SWIFT, encoding="utf-8") as f:
            text = f.read()
    lines = [ln for ln in text.splitlines() if DOOR in ln]
    ok = len(lines) == 1 and re.search(r"if\s+SettingsPhoneState\.testCopy\s*\{\s*c\[", lines[0]) is not None
    return [("test-door-absent-from-a-real-copy", "pass" if ok else "fail", "%d line(s) name the door; guarded: %s" % (len(lines), ok))]


SWIFT_DIR = os.path.join(ROOT, "Sources", "Features", "SettingsPhone")


def design_members():
    """{enum: {member}} read from Sources/Design/WhooshSpacing.swift: every `static let|var|func <name>` inside `enum WhooshSpacing` and `enum WhooshMetrics`."""
    with open(os.path.join(ROOT, "Sources", "Design", "WhooshSpacing.swift"), encoding="utf-8") as f:
        text = f.read()
    out = {}
    for name in ("WhooshSpacing", "WhooshMetrics"):
        body = text.split("enum %s" % name, 1)[-1].split("\n}\n", 1)[0]
        out[name] = set(re.findall(r"static (?:let|var|func) ([A-Za-z0-9_]+)", body))
    return out


def look_cases(files=None):
    """Source cases of the look (rulings of 20 Nov): no amber words (a warning is a dot before words in their ink); section titles in small capitals in the
    third ink; the App icon card draws the bundle's icon picture, never the brand mark. `files` is {name: text}; by default the part's own files."""
    if files is None:
        files = {}
        for n in sorted(os.listdir(SWIFT_DIR)):
            if n.endswith(".swift"):
                with open(os.path.join(SWIFT_DIR, n), encoding="utf-8") as f:
                    files[n] = f.read()
    amber = [n for n, t in files.items() for ln in t.splitlines() if "foregroundStyle" in ln and "WhooshPalette.warning" in ln]
    section = files.get("SettingsPhoneKit.swift", "").split("struct SettingsPhoneSection", 1)[-1].split("\n}\n", 1)[0]
    caps = ".textCase(.uppercase)" in section and "tertiaryLabel" in section
    items = files.get("SettingsPhoneItems.swift", "")
    denied_ok = 'case .notifications: return NoticeLive.status == "denied" ? Words.text("Off") : SettingsPhoneWords.iphoneSettings' in items
    # a gradient is allowed only for the small Lock Screen picture of the Notifications page (the board's `.sty i` wallpaper, from the aurora tokens)
    hued = [n for n, t in files.items() for ln in t.splitlines() if not ln.strip().startswith("//") and (
        re.search(r"\bhue:|\bvar hue\b", ln) or (n != "SettingsPhoneNotificationsPage.swift" and "LinearGradient" in ln))]
    swipes = files.get("SettingsPhoneSwipesPage.swift", "")
    sample = "stripStyle: .sample" in swipes.split("SwipeRow(", 1)[-1].split("{", 1)[0] if "SwipeRow(" in swipes else False
    own = [n for n, t in files.items() for ln in t.splitlines() if not ln.strip().startswith("//") and re.search(
        r"cardRadius|SettingsPhoneMetrics\.(row|choiceRow)\b|Divider\(inset:|minHeight:\s*\d|cornerRadius:\s*(14|24)\b", ln)]
    kit = files.get("SettingsPhoneKit.swift", "")
    row_ok = 'hasSuffix(".fill")' in kit and 'replacingOccurrences(of: ".fill"' not in kit and "WhooshMetrics.unreadDot" in kit and "paneIconGap" in kit
    accts = files.get("SettingsPhoneAccountsPage.swift", "")
    one_card = "session.sections" not in accts and "SettingsPhoneSection(" not in accts and "style: .callout" in accts
    acct = files.get("SettingsPhoneAccountPage.swift", "")
    head_ok = "showsTitle: false" in acct and "EmblemMark(" in acct and 'Text("Colour")' not in acct and "colourHeader" not in acct
    gen = files.get("SettingsPhoneGeneralPage.swift", "")
    gen_ok = gen.count("icon:") >= 3 and "accentValue: true" in gen
    members = design_members()
    wrong = sorted({"%s.%s" % (e, m) for t in files.values() for e, m in re.findall(r"\b(WhooshSpacing|WhooshMetrics)\.([A-Za-z0-9_]+)", t) if m not in members.get(e, set())})
    typed = [n for n, t in files.items() for ln in t.splitlines() if not ln.strip().startswith("//") and re.search(
        r'"chevron\.right"|systemName: symbol\.replacing|PhoneType\.groupRow\)\.foregroundStyle\(WhooshPalette\.secondaryLabel\)|paneIcon\b', ln)]
    frame_ok = ("PhoneGroupSign(" in files.get("SettingsPhoneKit.swift", "") and "PhoneGroupChevron()" in files.get("SettingsPhoneKit.swift", "")
                and "PhoneGroupCount(" in files.get("SettingsPhoneRows.swift", "") and "emphasized: true" in files.get("SettingsPhoneHome.swift", ""))
    rows = files.get("SettingsPhoneRows.swift", "")
    drawn = [n for n, x in files.items() if re.search(r"struct SettingsPhoneSwitch\b|SettingsPhoneSwitch\(|switchWidth|Capsule\(\)\.fill\(WhooshPalette\.accent\) \} else", x)]
    switch_ok = "Toggle(" in rows and not drawn
    kit_t = files.get("SettingsPhoneKit.swift", "")
    back_ok = "PhoneTopBack(" in kit_t and "SettingsPhoneBack(" in files.get("SettingsPhoneAccountPage.swift", "")
    dev = files.get("SettingsPhoneSyncPage.swift", "")
    dev_ok = "settingsTwoLineRow()" in dev and "PHONE_TWO_LINE_ROW_PT" in files.get("SettingsPhoneKit.swift", "") and "SettingsPhoneNote(text: SettingsPhoneWords.syncLine + " in dev and "style: .footnote" in dev
    sw_ok = "trySwipe).padding(.bottom, WhooshSpacing.s12)" in files.get("SettingsPhoneSwipesPage.swift", "")
    dim_ok = ("PhoneFrameDim(id:" in files.get("SettingsPhoneAccountPage.swift", "")) and not any(("Scrim" in t or "Color.black.opacity" in t.replace("configuration.isPressed", "")) and n != "SettingsPhoneKit.swift" for n, t in files.items()) and "windowScrim" not in files.get("SettingsPhoneKit.swift", "") and "sheetScrim" not in files.get("SettingsPhoneKit.swift", "")
    head_ok2 = "colourDot: CGFloat = 20" in files.get("SettingsPhoneMetrics.swift", "") and "colours(a).fixedSize().layoutPriority(1)" in files.get("SettingsPhoneAccountPage.swift", "") and "fixedSize(horizontal: true" not in files.get("SettingsPhoneAccountPage.swift", "")
    own_tint = [n for n, t in files.items() for ln in t.splitlines() if ".tint(" in ln and not ln.strip().startswith("//")]
    kt = files.get("SettingsPhoneKit.swift", "")
    pitch_ok = "Color.clear.frame(height: 0).overlay(alignment: .top) { PhoneHair(" in kt and ".padding(.top, WhooshSpacing.s12)   // the shared caption" in kt and ".padding(.bottom, WhooshSpacing.s4)   //" not in kt
    src_ok = "settingsTwoLineRow()" in files.get("SettingsPhoneAccountsPage.swift", "") and "SettingsPhoneTwoLine(" in files.get("SettingsPhoneSyncPage.swift", "") and "headLift" in files.get("SettingsPhoneAccountPage.swift", "")
    dots_ok = "colourGap: CGFloat = 9" in files.get("SettingsPhoneMetrics.swift", "") and "padding(-(gap + ring))" in files.get("SettingsPhoneAccountPage.swift", "") and "SettingsPhoneMetrics.colourGap" in files.get("SettingsPhoneAccountPage.swift", "")
    sync_ok = "syncNowLift" in files.get("SettingsPhoneSyncPage.swift", "")
    return [("colour-dots-at-the-boards-size", "pass" if dots_ok else "fail", "20 across on a 29 pitch, the chosen ring drawn outside: %s" % dots_ok),
            ("sync-now-line-lift", "pass" if sync_ok else "fail", "the Sync now line carries its 2 point lift: %s" % sync_ok),
            ("two-line-form-and-head-lift-in-source", "pass" if src_ok else "fail", "Accounts and Devices share the two-line form; the head card carries its lift: %s" % src_ok),
            ("row-pitch-and-caption-place", "pass" if pitch_ok else "fail", "the hairline adds no height (pitch 49), the shared caption keeps 12 above and 0 below (unit N1b: the Notifications page's own gap went with the page): %s" % pitch_ok),
            ("no-own-switch-tint", "pass" if not own_tint else "fail", "a tint set by this part (the frame tints the root once): %s" % ", ".join(sorted(set(own_tint)))),
            ("off-switch-is-a-grey-pill", "pass" if switch_ok else "fail", "every switch is the system's Toggle, none drawn by hand (no Capsule track or knob): %s" % switch_ok),
            ("account-back-key-has-its-chevron", "pass" if back_ok else "fail", "the account page's back link is the frame's PhoneTopBack with its own words: %s" % back_ok),
            ("devices-lines-at-the-ledger-height", "pass" if dev_ok else "fail", "two-line rows at PHONE_TWO_LINE_ROW_PT, a footnote second line, one flowing paragraph: %s" % dev_ok),
            ("swipes-note-spacing", "pass" if sw_ok else "fail", "the note 14 under the sample (the card gap) and 10 above the list: %s" % sw_ok),
            ("remove-confirm-uses-the-frames-dim", "pass" if dim_ok else "fail", "the remove confirm's dim is PhoneFrameDim and no scrim of the part's own is drawn: %s" % dim_ok),
            ("account-head-dots-and-address", "pass" if head_ok2 else "fail", "the dots keep their size and are never squeezed, the address cuts at its end and no fixed width widens the column: %s" % head_ok2),
            ("signs-chevrons-values-are-the-frames", "pass" if (not typed and frame_ok) else "fail", "an own sign size, chevron or value style in: %s (frame styles used: %s)" % (", ".join(sorted(set(typed))), frame_ok)),
            ("design-members-exist", "pass" if not wrong else "fail", "a WhooshSpacing or WhooshMetrics member read here that its enum does not declare: %s" % ", ".join(wrong)),
            ("general-lines-carry-signs", "pass" if gen_ok else "fail", "a sign tile on the emblems, undo and quick start lines, Show again in the accent: %s" % gen_ok),
            ("account-head-is-the-card-with-dots", "pass" if head_ok else "fail", "no large title, the round emblem and name in the card, the colour dots at its right, no Colour row: %s" % head_ok),
            ("accounts-one-card-at-the-rows-size", "pass" if one_card else "fail", "one card, no group words, the state at the row's size: %s" % one_card),
            ("home-row-follows-the-drawing", "pass" if row_ok else "fail", "outlined sign (.fill stripped), 7 pt dot beside its value, the drawn tile-to-word gap: %s" % row_ok),
            ("group-card-takes-the-frames-numbers", "pass" if not own else "fail", "a card radius, row height or divider inset of this part's own in: %s" % ", ".join(sorted(set(own)))),
            ("sample-row-passes-the-sample-strip-style", "pass" if sample else "fail", "the SwipeRow call of the sample line passes stripStyle: .sample: %s" % sample),
            ("no-hue-on-tiles", "pass" if not hued else "fail", "a hue or a gradient on an icon tile in: %s" % ", ".join(sorted(set(hued)))),
            ("no-amber-words", "pass" if not amber else "fail", "amber foregroundStyle in: %s" % ", ".join(amber)),
            ("section-titles-small-capitals-third-ink", "pass" if caps else "fail", "textCase uppercase and tertiaryLabel in SettingsPhoneSection: %s" % caps),
            ("notifications-line-says-off-when-denied", "pass" if denied_ok else "fail", "the home's Notifications line reads Off when the permission is denied, else iPhone Settings: %s" % denied_ok)]


MUTANTS_LANG = [("de-gap", "languages-all-at-once", "one string left out of the German column: the screen answers English in German")]


def missing_copy_case():
    """The broken copy of the inputs: this file alone in an empty tree. It must end with no traceback, say NOT JUDGED naming a missing file, print the
    totals line and exit 1."""
    import shutil
    import subprocess
    d = tempfile.mkdtemp(prefix="sphmiss")
    try:
        os.makedirs(os.path.join(d, "checks"))
        shutil.copy(os.path.abspath(__file__), os.path.join(d, "checks", "settingsphone-check.py"))
        p = subprocess.run([sys.executable, "-I", os.path.join(d, "checks", "settingsphone-check.py")], capture_output=True, text=True, timeout=60)
        return ("Traceback" not in p.stderr and "NOT JUDGED" in p.stderr and "Localizable.xcstrings" in p.stderr
                and p.stdout.strip().endswith("1 checks, 0 failed, 1 not judged") and p.returncode == 1)
    finally:
        shutil.rmtree(os.path.join(d, "checks"))
        os.rmdir(d)


def selftest():
    """The base model: every case passes. Each mutant: its own case goes red. Exit 0 only then."""
    CEILING[0] = 0.2
    bad = 0
    base = with_fake(Model(set()), lambda r: run_checks(r))
    line, f, u = summary(base)
    print("base model: " + line)
    if f or u:
        bad += 1
        for n, st, d in base:
            if st != "pass":
                print("  BASE %s %s: %s" % (st.upper(), n, d))
    lang = with_fake(Model(set()), lambda r: languages_case(r, CODES))
    print("base model, languages: %s" % ("every word in each of the 14 languages" if lang[0] == lang[1] else "WRONG %r" % (lang[0],)))
    bad += 0 if lang[0] == lang[1] else 1
    print("| check | mutant | mutation | seen red |")
    print("|---|---|---|---|")
    for name, mut, words, _fn in CHECKS:
        res = with_fake(Model({mut}), lambda r, name=name: run_checks(r, only=lambda n: n == name))
        red = [n for n, st, _d in res if st == "fail"]
        ok = name in red
        bad += 0 if ok else 1
        print("| %s | %s | %s | %s |" % (name, mut, words, ("red on %s" % name) if ok else "NOT RED (red: %s)" % red))
    for name in ("accounts-follow-the-engine-live", "account-page-account-follows-the-engine-live"):
        res = with_fake(Model({"row-misses-reauth"}), lambda r, name=name: run_checks(r, only=lambda n: n == name))
        ok = name in [n for n, st, _d in res if st == "fail"]
        bad += 0 if ok else 1
        print("| %s | row-misses-reauth | the row follows the refusal but keeps 'Sign in again' after the sign-in | %s |" % (name, ("red on %s" % name) if ok else "NOT RED"))
    for mut, name, words in MUTANTS_LANG:
        got = with_fake(Model({mut}), lambda r: languages_case(r, CODES))
        lines = got[0][0]
        ok = got[0] != got[1] and any(x.startswith("de:") for x in lines)
        bad += 0 if ok else 1
        print("| %s | %s | %s | %s |" % (name, mut, words, ("red on de: %s" % lines[0]) if ok else "NOT RED"))
    # the source half, on a copy of the catalogue: a key left out of the German column is red, the full copy is green
    full = {k: {"localizations": {c: {"stringUnit": {"value": v}} for c, v in t.items()}} for k, t in NEW_STRINGS.items()}
    short = json.loads(json.dumps(full))
    del short["Swipes"]["localizations"]["de"]
    green = source_cases(full)[0][1] == "pass"
    red = source_cases(short)[0][1] == "fail"
    bad += (0 if green else 1) + (0 if red else 1)
    print("| catalogue-holds-the-new-strings | key-left-out-of-de | Swipes missing from the German column of a catalogue copy | %s |" % ("red" if red else "NOT RED"))
    with open(CLICKS_SWIFT, encoding="utf-8") as f:
        swift = f.read()
    door_green = door_case(swift)[0][1] == "pass"
    door_red = door_case(swift.replace("if SettingsPhoneState.testCopy { c[", "c[")) [0][1] == "fail"
    bad += (0 if door_green else 1) + (0 if door_red else 1)
    print("| test-door-absent-from-a-real-copy | door-unguarded | the door registered without `if SettingsPhoneState.testCopy` | %s |" % ("red" if door_red else "NOT RED"))
    print("door source case on the real file: %s" % ("green" if door_green else "WRONG"))
    nov = with_fake(Model({"no-fail-verb"}), lambda r: run_checks(r, only=lambda n: n == "accounts-follow-the-engine-live"))
    nj = nov[0][1] == "unjudged" and "fail-account" in nov[0][2]
    bad += 0 if nj else 1
    print("| accounts-follow-the-engine-live | no-fail-verb | the app does not know `fixture fail-account`: NOT JUDGED naming the verb | %s |" % ("red (NOT JUDGED, verb named)" if nj else "NOT RED"))
    real = {n: open(os.path.join(SWIFT_DIR, n), encoding="utf-8").read() for n in os.listdir(SWIFT_DIR) if n.endswith(".swift")}
    green = [x[1] for x in look_cases(real)] == ["pass"] * 23
    bad += 0 if green else 1
    print("look source cases on the real files: %s" % ("green" if green else "WRONG %r" % look_cases(real)))
    broken = [("colour-dots-at-the-boards-size", "dots-small", "SettingsPhoneMetrics.swift", lambda t: t.replace("colourGap: CGFloat = 9", "colourGap: CGFloat = 2")),
              ("sync-now-line-lift", "sync-low", "SettingsPhoneSyncPage.swift", lambda t: t.replace("syncNowLift", "zero")),
              ("two-line-form-and-head-lift-in-source", "own-two-line", "SettingsPhoneSyncPage.swift", lambda t: t.replace("SettingsPhoneTwoLine(", "VStack(")),
              ("row-pitch-and-caption-place", "caption-moved", "SettingsPhoneKit.swift", lambda t: t.replace(".padding(.top, WhooshSpacing.s12)   // the shared caption", ".padding(.top, WhooshSpacing.s6).padding(.bottom, WhooshSpacing.s4)   // the shared caption")),
              ("no-own-switch-tint", "tint-returns", "SettingsPhoneRows.swift", lambda t: t + "\nlet x = Toggle(\"\", isOn: .constant(true)).tint(WhooshPalette.accent)\n"),
              ("off-switch-is-a-grey-pill", "hand-drawn-switch", "SettingsPhoneRows.swift", lambda t: t + "\nstruct SettingsPhoneSwitch: View { var body: some View { Capsule() } }\n"),
              ("account-back-key-has-its-chevron", "back-no-chevron", "SettingsPhoneKit.swift", lambda t: t.replace("PhoneTopBack(", "Text(")),
              ("devices-lines-at-the-ledger-height", "devices-tall", "SettingsPhoneSyncPage.swift", lambda t: t.replace("settingsTwoLineRow()", "frame(minHeight: 64)")),
              ("swipes-note-spacing", "note-tight", "SettingsPhoneSwipesPage.swift", lambda t: t.replace(".padding(.bottom, WhooshSpacing.s12)", ".padding(.bottom, WhooshSpacing.s20)")),
              ("remove-confirm-uses-the-frames-dim", "own-scrim", "SettingsPhoneAccountPage.swift", lambda t: t.replace("PhoneFrameDim(id:", "Rectangle().fill(WhooshPalette.windowScrim); let q = (id:")),
              ("account-head-dots-and-address", "head-cut", "SettingsPhoneAccountPage.swift", lambda t: t.replace("colours(a).fixedSize().layoutPriority(1)", "colours(a).layoutPriority(-1)") + "\nlet w = Text(\"\").fixedSize(horizontal: true, vertical: false)\n"),
              ("signs-chevrons-values-are-the-frames", "own-chevron", "SettingsPhoneRows.swift", lambda t: t + '\nlet c = Image(systemName: "chevron.right")\n'),
              ("design-members-exist", "wrong-member", "SettingsPhoneKit.swift", lambda t: t.replace("WhooshMetrics.unreadDot", "WhooshSpacing.unreadDot", 1)),
              ("general-lines-carry-signs", "general-no-signs", "SettingsPhoneGeneralPage.swift", lambda t: t.replace("accentValue: true", "")),
              ("account-head-is-the-card-with-dots", "head-titled", "SettingsPhoneAccountPage.swift", lambda t: t.replace("showsTitle: false", "showsTitle: true")),
              ("accounts-one-card-at-the-rows-size", "accounts-grouped", "SettingsPhoneAccountsPage.swift", lambda t: t + "\nlet s = session.sections\n"),
              ("home-row-follows-the-drawing", "row-filled-signs", "SettingsPhoneKit.swift", lambda t: t.replace('hasSuffix(".fill")', 'hasSuffix(".none")')),
              ("group-card-takes-the-frames-numbers", "card-own-radius", "SettingsPhoneKit.swift", lambda t: t + "\nlet r = 52 as CGFloat; let v = Color.clear.frame(minHeight: 52)\n"),
              ("sample-row-passes-the-sample-strip-style", "strip-live", "SettingsPhoneSwipesPage.swift", lambda t: t.replace("stripStyle: .sample,", "")),
              ("no-hue-on-tiles", "tile-hue", "SettingsPhoneSwipesPage.swift", lambda t: t + "\nlet x = PhonePaneIcon(symbol: s, hue: SettingsHue.green)\n"),
              ("no-amber-words", "amber-words", "SettingsPhoneSyncPage.swift", lambda t: t + "\n.foregroundStyle(WhooshPalette.warning)\n"),
              ("section-titles-small-capitals-third-ink", "section-plain", "SettingsPhoneKit.swift", lambda t: t.replace(".textCase(.uppercase)", "")),
              ("notifications-line-says-off-when-denied", "denied-unsaid", "SettingsPhoneItems.swift", lambda t: t.replace('Words.text("Off")', 'SettingsPhoneWords.iphoneSettings'))]
    for name, mut, fname, f in broken:
        copy = dict(real); copy[fname] = f(copy[fname])
        red = dict((n, st) for n, st, _d in look_cases(copy))[name] == "fail"
        bad += 0 if red else 1
        print("| %s | %s | %s broken in a copy of the text | %s |" % (name, mut, fname, "red" if red else "NOT RED"))
    gone = missing_copy_case()
    bad += 0 if gone else 1
    print("| inputs-missing-is-not-judged | input-file-missing | the check copied alone into an empty tree: no Python error, NOT JUDGED naming the file, exit 1 | %s |" % ("red (NOT JUDGED, file named)" if gone else "NOT RED"))
    print("source half on a full copy of the catalogue: %s" % ("green" if green else "WRONG"))
    print("selftest: %s" % ("every check seen red on its mutant" if not bad else "%d problem(s)" % bad))
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if INPUT_ERROR and "--selftest" not in sys.argv:
        print("NOT JUDGED: %s" % INPUT_ERROR, file=sys.stderr)
        print("1 checks, 0 failed, 1 not judged")
        return 1
    langs = "--languages" in sys.argv
    codes = CODES
    if langs:
        i = sys.argv.index("--languages")
        want = sys.argv[i + 1] if i + 1 < len(sys.argv) else "all"
        codes = CODES if want == "all" else [c for c in want.split(",") if c in CODES]
    try:
        rig = Rig(os.environ.get("WHOOSH_SOCKET_DIR") or os.environ.get("D") or "").connect()
    except (Unreadable, OSError) as e:
        print("could not drive: %s" % e, file=sys.stderr)
        names = ["languages-all-at-once"] if langs else [n for n, *_ in CHECKS]
        res = [(n, "unjudged", str(e)) for n in names]
    else:
        if langs:
            try:
                got, want_ = languages_case(rig, codes)
                res = [("languages-all-at-once", "pass" if got == want_ else "fail", "expected %r, got %r" % (want_, got))]
            except Unreadable as e:
                res = [("languages-all-at-once", "unjudged", str(e))]
        else:
            res = run_checks(rig) + source_cases() + door_case() + look_cases()
    line, f, u = summary(res)
    for n, st, d in res:
        if st != "pass":
            print("  %s %s: %s" % (st.upper(), n, d), file=sys.stderr)
    print(line)
    return 1 if (f or u) else 0


if __name__ == "__main__":
    sys.exit(main())
