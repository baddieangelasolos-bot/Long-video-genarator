# Make bridge: how code changes are pushed

Chats push code to this repo through the Make scenario "Claude Control Bridge", which calls the GitHub API.
Rule: one push = one batch commit. The bridge's token can write repository contents, not workflow files.

## Batch commit (one scenario run = one commit with many files, 4 API calls)
- `lookup_url` = `/repos/OWNER/REPO/commits/main`, `method` = `POST`
- `url` = `/repos/OWNER/REPO/git/trees`, `body` = `{"base_tree": TREE, "tree": [{"path", "mode": "100644", "type": "blob", "content"}, ...]}`
- `url2` = `/repos/OWNER/REPO/git/commits`, `body2` = `{"message": "...", "tree": TREE2, "parents": [PARENT]}`
- `url3` = `/repos/OWNER/REPO/git/refs/heads/main`, `body3` = `{"sha": COMMIT}`

TREE, TREE2, PARENT and COMMIT stand for the bridge's placeholders: the same word in capitals with two underscores
before and after it (&#95;&#95;TREE&#95;&#95; and so on). The bridge replaces them with the real values.

## Other modes
- Single file (2 calls): `lookup_url` = the file's `/contents/` path, `method` = `PUT`, `url` = the same path, and a body
  with the SHA placeholder (&#95;&#95;SHA&#95;&#95;) where the file's current SHA goes.
- New branch (1 call): `method` = `POST`, `url` = `/repos/OWNER/REPO/git/refs`, `lookup_url` = `/user`,
  `body` = `{"ref": "refs/heads/NAME", "sha": "<commit sha>"}`. Used for `v1-stable` on 29 Nov 2026.
- Blob (1 call): `method` = `POST`, `url` = `/repos/OWNER/REPO/git/blobs`, `lookup_url` = `/user`,
  `body` = `{"content": "...", "encoding": "utf-8"}`.

## Rules learned
- Never write files under `.github/workflows` through the bridge (no workflow scope); the owner edits those by hand.
- File contents must not contain the placeholder words: the bridge replaces them anywhere in the body, file contents included.
- The bridge returns no output. Check every push with `git ls-remote` and a fresh clone compared byte for byte;
  raw.githubusercontent.com can show the old content for some minutes.
- Size: a 75 KB batch body worked in one call (28 Nov 2026). For more, upload the big files first as blobs (one call each),
  compute each blob's SHA locally with `git hash-object FILE`, then send the batch with tree entries
  `{"path", "mode": "100644", "type": "blob", "sha"}` for those files. If a blob is missing or differs, the tree call
  fails and nothing is committed (used for the workflow v2 push, 29 Nov 2026).
- Undo to workflow v1: one batch commit that sets the code files back to branch `v1-stable`; a file that v2 added is
  deleted with a tree entry whose `sha` is `null`.
