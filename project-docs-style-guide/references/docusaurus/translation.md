# Docusaurus: translating the guide (French, Arabic)

What is translated: **the user guide and the site's labels** (navbar, footer, sidebar categories,
homepage). The developer docs stay in English; Docusaurus shows the English page in every locale
that has no translation of it, so nothing breaks.

Translate a page **after its English version is settled** (reviewed, or merged). Translating a draft
doubles every later correction.

## Where translations live

| English | Translation (locale `ar`; same for `fr`) |
| --- | --- |
| `guide/orders/refund.md` | `i18n/ar/docusaurus-plugin-content-docs/current/orders/refund.md` |
| `dev/architecture.md` (only if ever needed) | `i18n/ar/docusaurus-plugin-content-docs-dev/current/architecture.md` |
| `_category_.json` labels, sidebar labels | `i18n/ar/docusaurus-plugin-content-docs/current.json` |
| navbar, footer | `i18n/ar/docusaurus-theme-classic/navbar.json`, `footer.json` |
| homepage and other `<Translate>` strings | `i18n/ar/code.json` |

Same relative path and file name as the English page: that is how Docusaurus pairs them.

## Workflow

1. **Labels.** `npm run write-translations -- --locale ar` writes (or adds missing keys to) the JSON
   files above. Fill each `"message"`; leave `"description"`. It does not overwrite existing
   messages; rerun it after adding a navbar item, category or `<Translate>` string.
2. **Pages.** Copy the English file to its translation path and translate the title and body. Keep the
   front matter keys, `sidebar_position` and `sources:` identical, and add `reviewed: false` unless a
   native speaker has checked it (see "Quality").
3. **The application's own words.** Button and menu labels must be the ones the user sees in that
   language: take them from the application's translations (Django `locale/ar/LC_MESSAGES/django.po`
   `msgstr`, Flutter `lib/l10n/app_ar.arb` or the slang files), never a fresh translation of the
   English label. If the application has no Arabic for a label, the guide uses what the screen shows
   and the gap is reported to the user.
4. **Images.** A relative image path in a translated page resolves next to the translated file, so
   `./img/refund.png` fails the build there. Either put a localized screenshot at that path
   (`i18n/ar/docusaurus-plugin-content-docs/current/orders/img/refund.png`), or point at the English
   one with `![…](@site/guide/orders/img/refund.png)`. Arabic UI is mirrored: an English screenshot in
   the Arabic guide confuses more than it helps.
5. **Check.** `npm run start:ar` to read it in place, `npm run build` (all locales), then
   `check_docs.py`, which lists `orphan`, `outdated`, `untranslated` and `unreviewed` pages.

## Keeping translations current

`check_docs.py` flags a translation as `outdated` when its English page changed after it. To see
exactly what changed in English since the translation was last touched:

```bash
t=i18n/ar/docusaurus-plugin-content-docs/current/orders/refund.md
git diff "$(git log -1 --format=%H -- "$t")" -- guide/orders/refund.md
```

Apply the same change to the translation. A missing translation is never an error (English shows);
a wrong one is, so an outdated page that can't be updated now is better deleted than left misleading,
if the user agrees.

## Arabic

- Direction is set by the locale (`direction: 'rtl'` in `LOCALE_CONFIGS`): the layout, sidebar and
  navbar mirror by themselves. `custom.css` keeps code, paths and commands left-to-right.
- Modern Standard Arabic, formal and plain. Keep sentences short; one step, one sentence.
- Digits: use what the application shows (0-9 or ٠-٩). Don't mix both kinds in one page.
- Arabic punctuation: comma `،`, question mark `؟`, semicolon `؛`.
- Mixed direction: a Latin word at the start or end of a line can jump to the wrong side. Put
  technical terms in backticks, or rephrase so the line starts with Arabic. Check in the browser,
  not in the editor.
- **Bold labels** are the exact Arabic labels of the application (step 3 above).
- Font: `custom.css` sets an Arabic font stack; self-host the brand font in `static/fonts/` with an `@font-face` rule for a consistent look.

## French

- *Vous*, imperative for steps: « Sélectionnez **Enregistrer** ».
- A space before `:` `;` `?` `!` and inside « guillemets »; use a non-breaking space (U+00A0, or the
  narrow U+202F) so the sign doesn't wrap onto the next line.
- Labels from `locale/fr/LC_MESSAGES/django.po` or `app_fr.arb`, as in step 3.

## Quality

A translation written by an agent is a draft: fluent, sometimes wrong in register or in a term the
users know by another name. Mark it `reviewed: false` and tell the user which pages need a native
speaker; the reviewer deletes the line when done. Don't present draft translations as reviewed.
