# What is money? From Newton's gold to Bitcoin

A single-page, scroll-driven visual explainer of ideas about what money is:
the gold standard, Keynes, Hayek, John Nash's "Ideal Money" and its ICPI, the
closest real-world arrangements, and the Bitcoin era up to December 2026.

Everything is in `index.html`. There is no build step and no dependencies
(fonts load from Google Fonts and fall back to system fonts offline).

## View it

Open `index.html` in a browser.

## Publish with GitHub Pages

1. Push this folder to a GitHub repository.
2. In the repository, open Settings, then Pages.
3. Under "Build and deployment", choose "Deploy from a branch", branch `main`, folder `/ (root)`.
4. The page appears at `https://<your-user>.github.io/<repo-name>/` after a minute or two.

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
