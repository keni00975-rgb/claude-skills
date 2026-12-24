# Obscura KF: changelog
## v1.1.1 (2026-12-23)
After a second external review.
- **Fixed:** PDF tables lost their rows and columns. Bordered tables now come as `cell | cell`, one line per row, with strikes marked per cell.
- Real test shipped: page 120 of the consolidated CLT (art. 580), with two revoked tables and the current one, 14 rows checked against the page image.
- DNS rebinding test now simulates the whole attack: public address when checked, private address when connecting. It fails if the protection is removed.
- Each reading has a `Connection` line that says whether the address was checked here or depends on the proxy; README explains it.
- `requirements-lock.txt` with exact versions. Tests: 19 to 22.
- On the CLT (204 pages), Law 8.112 and IN 48/2022, the new table reading kept every letter and digit of the previous one.
- Still not covered by a real page: an HTML table with struck cells (test page only).
## v1.1 (2026-12-23)
After an external review of v1.0.
- **Fixed:** in PDFs, crossed-out text came out as normal text. In the consolidated labour code (CLT) PDF, revoked articles looked current. Strikes are now found by the line drawn over the text, and underlines are not confused with them. PDF library changed from pypdf to pypdfium2.
- **Fixed:** gov.br viewer pages at `.pdf` addresses were reported as "human check"; the file behind them is now read.
- Security: the address really connected to is checked before the request is sent (DNS rebinding); passwords in `~/.netrc` are never sent.
- `--article N`: one whole article, with every version on the page.
- Report: format, lines with strikes, change notes, unread or hidden content, and "Legally in force: NOT CHECKED".
- Hiding and strikes set by the page's own `<style>` blocks are recognized.
- Instructions: finding pages is a separate step (web search); how to treat laws and validity.
- `requirements.txt`. Tests: 11 to 19.
- Read for real: CLT (PDF, 204 pages; one page compared by eye with its image, all strikes matched), Resolution CD/ANPD 1/2021 (HTML, 5 struck passages), Consumer Code, Tenancy Law, Law 13.467/2017, IN 48/2022 (PDF), Law 8.112 annotated.
## v1.0 (2026-12-23)
- First version: text and links from public pages, `--find`, paging, JSON, PDF, struck-out text in HTML, robots.txt, refusal handling.
- Not read: planalto.gov.br (drops the connection), stj.jus.br (asks for a human check).
