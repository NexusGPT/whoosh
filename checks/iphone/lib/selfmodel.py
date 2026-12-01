"""Model trees for the runner's own cases (lib/selfcases.py): a temporary folder holding only the files a case names."""
import os
import tempfile

PHONE_ROUTES = 'static let builtInSurfaces: Set<String> = ["iphone-inbox", "iphone-thread"]\n'
ROOT_STACK = "        // the ONE NavigationStack( of the phone\n        NavigationStack(path: p) { M() }\n"
REGISTRY = "        InboxPhoneRegistration.register()\n        ThreadPhoneRegistration.register()\n        PhoneOutsideRegistration.register()\n"
OUTSIDE = 'PhoneRegistry.addLink(host: "message") { url in A(url) }\nPhoneRegistry.addLink(host: "search") { _ in B() }\n'
PROJECT = "        CFBundleURLTypes:\n          - CFBundleURLName: io.nexus.whoosh\n            CFBundleURLSchemes: [whoosh]\n"
REG = {"InboxPhone": 'PhoneRegistry.addScreen(surface: "iphone-inbox", overlay: nil, door: ["iphone-inbox.back", "iphone-mailboxes.all"]) { _ in X() }\n',
       "ThreadPhone": 'PhoneRegistry.addScreen(surface: "iphone-thread", overlay: "iphone-thread", door: ["iphone-inbox.list.row.0"]) { _ in Y() }\n'
                      'PhoneRegistry.addPages(owner: "iphone-thread", read: { [] }, write: { _ in }) { p in Z(p) }\n'}


def tree(checks=None, files=None):
    t = tempfile.mkdtemp(prefix="iphone-run-self-")
    for name, text in (checks or {}).items():
        write(t, "checks/iphone/" + name, text)
    for rel, text in (files or {}).items():
        write(t, rel, text)
    return t


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as h:
        h.write(text)


def model_files(drop=None, extra=None):
    """The model registry tree: the root's files, the parts' registrations (`drop` one emptied), plus `extra` files."""
    reg = dict(REG)
    if drop:
        reg[drop] = "// no screen\n"
    files = {"Sources/App/PhoneRoutes.swift": PHONE_ROUTES, "Sources/App/PhoneRegistry.swift": REGISTRY, "Sources/App/PhoneRootStack.swift": ROOT_STACK,
             "Sources/App/PhoneOutsideRegistration.swift": OUTSIDE, "apps/ios/project.yml": PROJECT}
    files.update(extra or {})
    files.update({"Sources/Features/%s/%sRegistration.swift" % (k, k): v for k, v in reg.items()})
    return files
