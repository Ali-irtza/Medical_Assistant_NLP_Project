# Starter collection provenance

The seven bundled passages are short, manually written summaries of the following public CDC pages, checked on December 24, 2026. They are not a complete medical encyclopedia. Source text can change; review these summaries when updating the project.

| Page | Sections summarized | Passage IDs |
| --- | --- | --- |
| [About Handwashing](https://www.cdc.gov/clean-hands/about/index.html) | How it works; key times; sanitizer | handwashing-steps, handwashing-times, hand-sanitizer |
| [Antibiotic Do's and Don'ts](https://www.cdc.gov/antibiotic-use/about/index.html) | Appropriate use; prescription instructions | antibiotics-viruses, antibiotics-use |
| [About Sleep](https://www.cdc.gov/sleep/about/index.html) | Adult sleep duration; habits | sleep-duration, sleep-habits |

No copyrighted encyclopedia PDFs or patient documents are bundled. The original project report remains in the repository as a historical artifact; it describes the earlier prototype, not measured results for this release. There is no CDC affiliation or endorsement.

Web sources have section names and URLs, not invented PDF page numbers. Private PDF ingestion records the actual filename and one-based page number. Confirm permission before indexing or deploying any PDF collection.

## Gale encyclopedia collection

The repository owner supplied the third-edition PDF URL recorded in `data/gale_source.json`. The retrieved file is 64,360,451 bytes, contains 4,505 PDF pages and identifies the third edition (2006). Its SHA-256 is `e47c9d51740a674c572ffd4c1e0501ad8b4e89f4fa098eace8a1de8d2bca527c`.

The PDF and its extracted text are kept in ignored local/runtime storage, not committed to GitHub. The public application exposes brief previews and one-based PDF reader page links. It does not claim that the linked copy is openly licensed, that PDF reader pages equal printed volume page numbers, or that 2006 medical content represents current guidance. The earlier starter collection and its evaluation remain separate.
