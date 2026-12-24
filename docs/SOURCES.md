# Knowledge source

MediBot uses *The Gale Encyclopedia of Medicine*, third edition (2006), from the PDF URL supplied by the repository owner. Its title, edition, URL, expected byte count and SHA-256 are recorded in `data/gale_source.json`.

- PDF pages: 4,505
- Pages with extracted text: 4,489
- Indexed passages: 23,137
- File size: 64,360,451 bytes
- SHA-256: `e47c9d51740a674c572ffd4c1e0501ad8b4e89f4fa098eace8a1de8d2bca527c`

`data/private/` holds the downloaded PDF; `vectorstore/gale/` holds its search index. Both are excluded from Git. Public citations provide article titles and links to one-based PDF reader pages, which can differ from printed volume page numbers. The linked copy is not described as openly licensed, and the book is not redistributed in this repository.

The encyclopedia is dated. Its presence in the knowledge base and the inclusion of citations do not establish that generated answers reflect current medical guidance.
