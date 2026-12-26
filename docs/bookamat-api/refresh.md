# Upstream refresh: from a docs change to its impact

The steps from a change in bookamat's upstream docs to updated notes, for agents and the maintainer. Each step names who runs it and when it is done. The commands are in `README.md`, "Commands".

1. **Check** (agent): `fetch_api_docs.py --dry-run`. Done when it reports "no changes" (stop here) or names the added, removed and changed pages.
2. **Refresh** (maintainer, on the agent's request): `fetch_api_docs.py` writes a new `upstream/<time>/` folder, points `upstream/latest` at it and adds an entry to `upstream-changes.md` with `Affects:` still TODO. Done when `upstream/latest` is the new folder.
3. **Analyse** (agent), on a feature branch: `diff -u` each changed page between the previous and the new folder, and read each new page whole. Done when every changelog item and every changed page is sorted into one of: touches our code, only our notes, nothing.
4. **Fit the probe** (agent): `probe_api.py` finds a page's paths with `PATH_LINE` and skips the pages in `SKIP_PAGES`. Check every path a new or changed page adds, as an indented line starting with `/`, against that pattern; extend the pattern test-first where it doesn't match. Done when every documented path of the probed pages matches.
5. **Probe** (maintainer, on the agent's request): the full `probe_api.py` run, so `live/latest` is newer than the entry of step 2. Done when the run has written a folder or reported "no changes".
6. **Record** (agent): compare the probe with the previous one and with the new pages; update the notes (`<resource>.md`, a new one for a new resource), add the rows to `impact.md` as its "Rows come from" says, and fill in `Affects:`. A claim of the changelog that no probe shows stays in the notes as upstream's word, with the request that would verify it. Done when `Affects:` links the rows and names what touches nothing in current code.
7. **Ship** (agent): an issue for the refresh, commits on its branch, a PR; one issue per `open` row that work starts from.
