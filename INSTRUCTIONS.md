## Add or update a package

1. Copy the compiled `.deb` into `debs/`. Keep the older files there if you want Cydia to offer those versions.
2. For a new `Package` value, copy [the TubeReplacer+ depiction folder](depictions/dev.memeguyonyt.tubereplacerplus/) to `depictions/<bundle-id>/`. Set the `<id>` in `info.xml` to the exact `Package` value from the `.deb` and replace the other package details. To update a package, edit its existing `info.xml` and add a `<changes>` entry at the top of its `changelog.xml`.
3. Optionally add a PNG at `icons/<bundle-id>.png` for the package list and depiction.
4. From the repository root, run `python build_repo.py` with Python 3.10 or newer. The script writes `Packages`, `Packages.bz2`, `Packages.gz`, `Release`, and `repo.xml`. Run `python build_repo.py --watch` to rebuild while you work when packages, depiction XML, or icons change. Debian packages with Zstandard-compressed control archives need Python 3.14+ or a zstd-capable `tar` on PATH.

The shared views follow the [Reposi3 XML depiction layout](https://github.com/cydia-repo/cydia) and use the local cytyle stylesheet.

## Review and publish

1. Run `python build_repo.py` and then `python -m http.server 8000 --bind 127.0.0.1`. Open <http://127.0.0.1:8000/>, follow a package link, and check its details and changelog.
2. Before committing, run `git status --short` and review the changed files. Include the generated files, the new or updated package archives and depictions, and any icons or other site assets used by the pages.
3. Commit and push your reviewed changes. In **Settings → Pages**, use **Deploy from a branch**, then select **main** and **/ (root)**. The `.nojekyll` file lets Pages serve the raw index and package files. [GitHub Pages publishing settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
4. After deployment, add or refresh the source in Cydia and open the package depiction. Verify HTTPS access and rendering on the iOS 5–6 devices you intend to support.