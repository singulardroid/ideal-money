# What is money? From Newton's gold to Bitcoin

A single-page, scroll-driven visual explainer of ideas about what money is:
the gold standard, Keynes, Hayek, John Nash's "Ideal Money" and its ICPI, the
closest real-world arrangements, and the Bitcoin era up to December 2026.

The English page is `index.html`. It needs no build step and no dependencies
(fonts load from Google Fonts and fall back to system fonts offline). The
Russian, Chinese and Arabic versions in `ru/`, `zh/` and `ar/` are generated
from it (see "Languages" below).

## View it

Open `index.html` in a browser.

## Publish with GitHub Pages

1. Push this folder to a GitHub repository.
2. In the repository, open Settings, then Pages.
3. Under "Build and deployment", choose "GitHub Actions" as the source. The
   workflow in `.github/workflows/pages.yml` publishes the site on every push
   to `main`.
4. The page appears at `https://<your-user>.github.io/<repo-name>/` after a minute or two.

## Analytics

The pages contain a Google Analytics loader with a consent banner, but no
measurement ID: the code holds the placeholder `__GA_ID__`. The publish
workflow replaces it with the repository variable `GA_ID` (Settings, Secrets
and variables, Actions, Variables). Without that variable analytics stays off,
so a copy of this repository never reports to the original site's account.
The loader also runs only on `singulardroid.github.io`; change that host in
`index.html` and `letters.html` if you publish elsewhere with your own ID.

## Feedback

Readers leave comments through the issue form in
`.github/ISSUE_TEMPLATE/feedback.yml`, linked from the end of the page.

## Languages

The site is in English, Russian, Chinese and Arabic. The language bar at the top
of each page links to the same page in the other languages. The Arabic pages
are laid out right to left, with the drawings and charts mirrored.

The English pages (`index.html`, `letters.html`) are the source. Never edit the
files in `ru/`, `zh/` or `ar/` by hand: they are rebuilt from the English pages
and the translations in `i18n/`.

    python3 tools/i18n.py extract   # list every piece of text in i18n/en.json
    python3 tools/i18n.py check     # show what is missing in each language
    python3 tools/i18n.py build     # rebuild ru/, zh/ and ar/

Translations are keyed by a short hash of the English text. When you change an
English sentence, run `extract`, translate the new entries into
`i18n/ru.json`, `i18n/zh.json` and `i18n/ar.json`, then `build`. Until then the
changed sentence shows in English on the other pages. Text that the scripts
write (chart labels, slider messages) lives in the `i18n` JSON block near the
end of `index.html`.

## Updating

The "Where it stands" section and the last timeline entries carry dated
figures (Bitcoin prices, reserve holdings). Update them and the "Last updated"
line in the footer when you refresh the page. Sources are listed at the bottom
of the page.

## Portraits

The page shows initials in the round badges. To show portraits, add image
files you have the right to use to a `portraits/` folder beside `index.html`,
with exactly these names:

    portraits/newton.jpg   portraits/ricardo.jpg   portraits/keynes.jpg
    portraits/hayek.jpg    portraits/nash.jpg      portraits/back.jpg

Square images around 300 by 300 pixels work best. Any badge without a file
keeps its initials. Satoshi Nakamoto stays a question mark.

## Nash's 1955 letters

`letters.html` shows all 18 pages of John Nash's 1955 correspondence with the
US National Security Agency, each scan beside a transcript. The page images
are in `letters/`. Source: NASH_LETTERS1.PDF, released by the NSA in 2012.

## License

The text, charts, illustrations and code written for this site are released
under the [MIT License](LICENSE): anyone may use, copy, change and republish
them, as long as the copyright notice and a credit to this source stay with
them.

Material by others keeps its own terms: quotations and the documents linked
from the page belong to their authors, the portraits carry the licenses listed
in `portraits/CREDITS.md`, the 1955 letters are a public NSA release, and the
data series come from the sources named under the charts.
