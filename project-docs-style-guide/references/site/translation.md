# Translating the user guide (French, Arabic)

Only the user guide is translated, and the interface around it. The developer guide stays in English.

Translate a page **after its English version is settled** (reviewed, or merged). Translating a draft doubles every later
correction.

## Where translations live

| English | Arabic (same for `fr`) |
|---|---|
| `user_guide/orders/refund.md` | `user_guide/ar/orders/refund.md` |
| the guide's name and menu | `translations: {ar: {...}}` in `user_guide/.vitepress/config.ts` |
| search box, "On this page", "Next" | `LANGUAGES` in `guide.config.ts`; French and Arabic are done |

Same path and file name as the English page: that is how `check_docs.py` pairs them.

**A page without a translation does not exist in that language.** VitePress does not show the English one instead. So the
Arabic menu lists only translated pages, and the language menu opens the guide's first page, never a missing one. While a
translation is incomplete, say so on its first page.

## Workflow

1. **Pages.** Copy the English file to its place and translate the title and the text. Keep `sources:` as it is, and add
   `reviewed: false` unless a native speaker has checked it.
2. **Menu.** Add the page to that language's `sidebar`, with its path: `{text: '...', link: '/ar/orders/refund'}`.
3. **The application's own words.** Button and menu labels must be the ones the user sees in that language: take them from the
   application's translations (Django `locale/ar/LC_MESSAGES/django.po`, Flutter `lib/l10n/app_ar.arb` or the slang files),
   never a fresh translation of the English label. If the application has no Arabic for a label, the guide uses what the
   screen shows, and the gap is reported to the user.
4. **Links and images** are relative to the translated file. Arabic screens are mirrored: an English screenshot in the Arabic
   guide confuses more than it helps.
5. **Check.** Read it in the browser (`make user`), then `make build` and `make check`, which lists `orphan`, `outdated`,
   `untranslated` and `unreviewed` pages.

## Keeping translations current

`check_docs.py` says `outdated` when the English page changed after its translation. To see what changed since:

```bash
t=docs/user_guide/ar/orders/refund.md
git diff "$(git log -1 --format=%H -- "$t")" -- docs/user_guide/orders/refund.md
```

Apply the same change. A missing translation is a gap; a wrong one misleads. An outdated page that can't be updated now is
better taken out, if the user agrees.

## Arabic

- The layout, menu and search mirror by themselves (`dir: 'rtl'` in `LANGUAGES`). Code, paths and commands stay
  left-to-right.
- **Font: IBM Plex Sans Arabic**, served by the site itself: nothing is loaded from Google, and only Arabic pages download
  it. It was chosen side by side with Tajawal, Almarai, Cairo, Readex Pro, Noto Kufi, Noto Sans and Alexandria, for its
  letterforms, a real bold and matching Latin letters. If the application has its own Arabic font, use that one: replace the
  package in `package.json`, `theme/index.ts` and `theme/custom.css`. Check that it has a bold, since labels depend on it.
- Search ignores vowel signs, and finds a word with or without "ال" in front.
- Modern Standard Arabic, formal and plain. Short sentences; one step, one sentence.
- Digits: use what the application shows (0-9 or ٠-٩), and never both kinds in one page.
- Punctuation: comma `،`, question mark `؟`, semicolon `؛`.
- A Latin word at the start or end of a line can jump to the wrong side. Put technical terms in backticks, or rephrase so the
  line starts with Arabic. Check in the browser, not in the editor.

## French

- *Vous*, imperative for steps: « Sélectionnez **Enregistrer** ».
- A space before `:` `;` `?` `!` and inside « guillemets »; use a non-breaking space (U+00A0, or the narrow U+202F) so the
  sign doesn't wrap onto the next line.
- Labels from `locale/fr/LC_MESSAGES/django.po` or `app_fr.arb`. Search ignores accents.

## Quality

A translation written by an agent is a draft: fluent, sometimes wrong in register or in a term the users know by another name.
Mark it `reviewed: false` and tell the user which pages need a native speaker; the reviewer deletes the line when done. Don't
present draft translations as reviewed. The French and Arabic interface words in the template are drafts of this kind too.
