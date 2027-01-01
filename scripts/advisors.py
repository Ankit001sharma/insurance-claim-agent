"""Advisor accounts, from the command line. There is no sign-up page: every account is made here (the first
admin can also come from ADMIN_EMAIL and ADMIN_PASSWORD when the app starts).

    python -m scripts.advisors add asha@example.com --name "Asha Rao" --firm "Rao Insurance" [--licence X] [--admin]
    python -m scripts.advisors list
    python -m scripts.advisors edit asha@example.com [--name "Asha Rao"] [--firm "Rao Insurance"] [--licence X]
    python -m scripts.advisors disable asha@example.com
    python -m scripts.advisors enable asha@example.com
    python -m scripts.advisors reset-password asha@example.com

Passwords are asked for (twice) and never shown, and cannot be given on the command line, where the shell's
history would keep them. disable and reset-password sign the advisor out at once. Advisors change their own
password in the web app, under Settings; reset-password is for a forgotten one.
It works on the app's database: data/app/, or Postgres when POSTGRES_URL is set. For the deployed app see
docs/DEPLOY.md, "Advisor accounts".
"""
import argparse
import getpass
import sys

from backend import store
from backend.core import db, passwords


def _ask_password() -> str:
    first = getpass.getpass("Password: ")
    why_not = passwords.problem(first)
    if why_not:
        raise ValueError(why_not)
    if getpass.getpass("The same password again: ") != first:
        raise ValueError("the two passwords are not the same")
    return first


def _find(email: str) -> dict:
    advisor = store.find_advisor(email)
    if advisor is None:
        raise ValueError(f"there is no account for {store.clean_email(email)}")
    return advisor


def _add(args) -> None:
    if store.find_advisor(args.email):          # before asking for a password
        raise ValueError(f"there is already an account for {store.clean_email(args.email)}")
    new = store.create_advisor(args.email, args.name, args.firm, passwords.hash_password(_ask_password()),
                               args.licence, "admin" if args.admin else "advisor")
    print(f"Added {new['email']} ({new['role']}).")


def _list(_args) -> None:
    advisors = store.list_advisors()
    if not advisors:
        print("No accounts yet.")
    for a in advisors:
        state = "active" if a["active"] else "disabled"
        print(f"{a['email']}  {a['role']}  {state}  {a['name']}, {a['firm'] or 'no firm'}  "
              f"licence: {a['irdai_licence'] or '-'}  last sign-in: {a['last_login_at'] or 'never'}")


def _disable(args) -> None:
    advisor = _find(args.email)
    store.disable_advisor(advisor["id"])
    print(f"Disabled {advisor['email']} and signed them out. Their cases are kept.")


def _enable(args) -> None:
    advisor = _find(args.email)
    if advisor["active"]:
        raise ValueError(f"{advisor['email']} is not disabled")
    store.enable_advisor(advisor["id"])
    print(f"Enabled {advisor['email']}. Their old password works again; if anyone else may know it, "
          f"run: reset-password {advisor['email']}")


def _edit(args) -> None:
    advisor = _find(args.email)
    given = {k: v.strip() for k, v in (("name", args.name), ("firm", args.firm), ("irdai_licence", args.licence))
             if v is not None}
    if not given:
        raise ValueError("say what to change: --name, --firm or --licence")
    for field in ("name", "firm"):
        if given.get(field) == "":
            raise ValueError(f"the {field} cannot be empty")
    new = {k: given.get(k, advisor[k]) for k in ("name", "firm", "irdai_licence")}
    store.update_advisor(advisor["id"], **new)
    print(f"Changed {advisor['email']}: {new['name']}, {new['firm'] or 'no firm'}, licence: {new['irdai_licence'] or '-'}")


def _reset_password(args) -> None:
    advisor = _find(args.email)
    store.set_password(advisor["id"], passwords.hash_password(_ask_password()))
    print(f"New password set for {advisor['email']}; they are signed out everywhere."
          + ("" if advisor["active"] else " The account is still disabled."))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m scripts.advisors", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = p.add_subparsers(required=True, metavar="command")
    add = commands.add_parser("add", help="make an account (asks for its password)")
    add.add_argument("email")
    add.add_argument("--name", required=True)
    add.add_argument("--firm", required=True)
    add.add_argument("--licence", help="IRDAI licence number (optional)")
    add.add_argument("--admin", action="store_true", help="an admin sees every case")
    add.set_defaults(do=_add)
    commands.add_parser("list", help="every account").set_defaults(do=_list)
    edit = commands.add_parser("edit", help="correct an account's name, firm or licence")
    edit.add_argument("email")
    edit.add_argument("--name")
    edit.add_argument("--firm")
    edit.add_argument("--licence", help='IRDAI licence number ("" removes it)')
    edit.set_defaults(do=_edit)
    for name, do, what in (("enable", _enable, "let a disabled account sign in again"),
                           ("disable", _disable, "stop an account from signing in"),
                           ("reset-password", _reset_password, "set a new password (asks for it)")):
        c = commands.add_parser(name, help=what)
        c.add_argument("email")
        c.set_defaults(do=do)
    args = p.parse_args(argv)
    print(f"Database: {'Postgres, ' + db.where() if db.postgres_url() else store.DB_PATH}")
    try:
        args.do(args)
    except (ValueError, RuntimeError) as e:     # RuntimeError: the database cannot be reached
        print(f"Not done: {e}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
