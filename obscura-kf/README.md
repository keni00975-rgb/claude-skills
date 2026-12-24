# Obscura KF

A small, honest reader for public web pages. Give it an address and it returns clean text and links. No API key and no paid service.

It borrows the idea and the name of [Obscura](https://github.com/h4ckf0r0day/obscura) (Apache 2.0), a headless browser. Obscura KF is written from scratch, uses none of its code, and is not affiliated with it.

## What it does
- Reads HTML, PDF and plain text; finds the main article when the page marks it.
- Finds a term, or one whole article of a law, in long pages.
- Marks crossed-out text, in HTML and in PDF. On law sites it usually means replaced or revoked wording.
- Reports what was left out, and states that legal validity was not checked.
- Identifies itself, follows robots.txt and waits at least 2 seconds between pages of the same site.

## What it does not do
- It does not search the web: it needs an address.
- It does not tell whether a law is in force.
- No stealth, proxies, captcha solving or logins. When a site says no, it stops.
- No social networks and no private or local addresses.
- It does not run JavaScript, so some modern pages come back empty (it says so).

## Files
- `SKILL.md`: instructions for Claude
- `scripts/obscura_kf.py`: the reader
- `requirements.txt`: libraries, with compatible ranges
- `requirements-lock.txt`: the exact versions used in the tests
- `tests/clt-art-580.pdf`: page 120 of the consolidated labour code published by the Brazilian government, used as a real test
- `tests/test_obscura_kf.py`: offline tests (`python3 tests/test_obscura_kf.py`)

Install with `pip install -r requirements.txt`. To rebuild the exact environment of the tests (Python 3.13), use `pip install -r requirements-lock.txt`.

## Security behind a proxy
**Direct connection:** the address really reached is checked before anything is sent. Private addresses are refused, even if the name changes its answer between the check and the connection (DNS rebinding).

**Through a proxy** (`HTTPS_PROXY`, as in Claude's cloud): the proxy looks up the name and connects, so Obscura KF cannot see the final address. The name is still checked first when it can be resolved locally, but **protection against DNS rebinding depends on the proxy**. Use a proxy that refuses private addresses.

Every reading shows which case applied, in the `Connection` line.

## Known limits
- Text hidden or crossed out only by an external style sheet is not recognized.
- Scanned PDFs are not read. In PDFs with formulas, a fraction bar can be taken for a strike.
- PDF tables keep rows and columns only when the PDF draws their borders as thin lines.

## License
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): use and adapt with credit, not for sale. Provided as is, without warranty. You are responsible for respecting each site's terms.
