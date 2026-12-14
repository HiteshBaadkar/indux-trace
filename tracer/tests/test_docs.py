"""The guides the team reads (December 14, 2026, with the client logins): README.md, HANDOFF.md, GETTING_STARTED.md,
deploy/README.md and tracer/HANDOFF.md.
  - no em or en dashes;
  - no secret in them: no password in the form users.py makes, no real key in a link or a setting, no real password hash;
  - every users.py command they name exists, and the sign-in numbers they state (hash rounds, lockout, session length,
    password length) are the ones users.py uses;
  - every relative link points at a file, and every "deploy/README.md, Step N" or "section N" exists there.
Reads the five files only: nothing is written and nothing leaves this machine."""
import contextlib, io, os, re, sys, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
import users  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DOCS = ['README.md', 'HANDOFF.md', 'GETTING_STARTED.md', 'deploy/README.md', 'tracer/HANDOFF.md']


def text(name):
    return (REPO / name).read_text(encoding='utf-8')


class Docs(unittest.TestCase):
    def test_no_em_or_en_dashes(self):
        for name in DOCS:
            for n, line in enumerate(text(name).splitlines(), 1):
                with self.subTest(doc=name, line=n):
                    self.assertNotRegex(line, '[–—]', f'{name}:{n} has an em or en dash')

    def test_no_secrets(self):
        a = re.escape(users.ALPHABET)
        password = re.compile(rf'(?<![\w-])[{a}]{{5}}(?:-[{a}]{{5}}){{3}}(?![\w-])')   # the shape users.new_password() makes
        key_link = re.compile(r'[?&]key=([A-Za-z0-9_-]{16,})')
        key_setting = re.compile(r'TRACER_(?:KEYS|ADMIN_KEY)=[\'"]?([^\s\'"`<]{16,})')
        real_hash = re.compile(r'pbkdf2_sha256\$\d+\$[A-Za-z0-9+/=]{8,}\$')
        self.assertTrue(password.search(users.new_password()), 'the password pattern must match what users.py makes')
        for name in DOCS:
            body = text(name)
            with self.subTest(doc=name):
                self.assertIsNone(password.search(body), f'{name} holds what looks like a generated password')
                self.assertEqual(key_link.findall(body), [], f'{name} holds what looks like a real key in a link')
                self.assertEqual([v for v in key_setting.findall(body) if not re.fullmatch(r"[\w<>:,.]*KEY[\w<>:,.]*", v)], [],
                                 f'{name} holds what looks like a real key in a setting')
                self.assertIsNone(real_hash.search(body), f'{name} holds what looks like a real password hash')

    def test_users_commands_exist(self):
        named = set()
        for name in DOCS: named |= set(re.findall(r'users\.py\s+([a-z][a-z-]*)', text(name)))
        self.assertTrue({'add', 'reset', 'disable', 'remove', 'list'} <= named, named)
        for action in sorted(named):
            with self.subTest(action=action), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as e: users.main([action, '--help'])
                self.assertEqual(e.exception.code, 0, f'the docs name "users.py {action}", which users.py does not have')

    def test_sign_in_numbers_match_the_code(self):
        """README.md, GETTING_STARTED.md, deploy/README.md and tracer/HANDOFF.md state these numbers in words: when the code
        changes one, change the docs with it"""
        self.assertEqual((users.EMAIL_LIMIT, users.IP_LIMIT), (5, 20))
        self.assertEqual((users.WINDOW, users.PAUSE), (15 * 60, 15 * 60))
        self.assertEqual((users.SESSION_DAYS, users.PASSWORD_MIN, users.ITERATIONS), (30, 12, 600_000))
        for name in ('README.md', 'deploy/README.md'):
            body = text(name)
            with self.subTest(doc=name):
                self.assertIn(f'{users.ITERATIONS:,}', body)
                self.assertRegex(body, r'(?i)five (?:wrong passwords|failures) for one email,? (?:\(or|or) twenty from one')
                self.assertIn('15 minutes', body)
                self.assertIn(f'{users.SESSION_DAYS} days', body)
        g = text('GETTING_STARTED.md')
        self.assertIn(f'{users.PASSWORD_MIN} characters or more', g)
        self.assertIn('five wrong passwords pause sign-in for that email for 15 minutes', g.lower())
        t = text('tracer/HANDOFF.md')
        self.assertIn(f'{users.EMAIL_LIMIT} failures for one email or {users.IP_LIMIT} from one address in 15 minutes', t)
        self.assertIn(f'{users.PASSWORD_MIN} to {users.PASSWORD_MAX} characters', t)

    def test_links_and_server_steps_exist(self):
        deploy = text('deploy/README.md')
        steps = set(re.findall(r'^\*\*Step (\d+)\.', deploy, re.M))
        sections = set(re.findall(r'^## (\d+)\.', deploy, re.M))
        for name in DOCS:
            body, here = text(name), (REPO / name).parent
            for target in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', body):
                if re.match(r'[a-z]+:', target): continue
                with self.subTest(doc=name, link=target):
                    self.assertTrue((here / target).exists(), f'{name} links to {target}, which does not exist')
            for m in re.finditer(r'deploy/README\.md\)?`?,? ([^.;:)\n]{1,60})', body):
                tail = m.group(1)
                for n in re.findall(r'\bStep (\d+)', tail):
                    with self.subTest(doc=name, step=n): self.assertIn(n, steps, f'{name} points at deploy/README.md Step {n}')
                for group in re.findall(r'\bsections? (\d+(?:(?:, | and )\d+)*)', tail):
                    for n in re.findall(r'\d+', group):
                        with self.subTest(doc=name, section=n): self.assertIn(n, sections, f'{name} points at deploy/README.md section {n}')


if __name__ == '__main__':
    unittest.main()
