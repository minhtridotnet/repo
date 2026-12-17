# Maintain or fork this Cydia repo

## Set up your fork

1. In `build_repo.py`, set `REPO_NAME` and `BASE_URL` to your repo name and GitHub Pages URL. Keep the trailing slash in `BASE_URL`.
2. Update the title, repo name, visible source URL, and **Add to Cydia** link in `index.html`. Update the repo name in both HTML pages under `depictions/`, and replace `CydiaIcon.png` with your repo icon.
3. Follow the build and Pages instructions below. The builder uses `BASE_URL` for the absolute `Depiction` links in `Packages`.

## Add or update a package

1. Copy the compiled `.deb` into `debs/`. Keep the older files there if you want Cydia to offer those versions.
2. For a new `Package` value, copy [the TubeReplacer+ depiction folder](depictions/dev.memeguyonyt.tubereplacerplus/) to `depictions/<bundle-id>/`. Set the `<id>` in `info.xml` to the exact `Package` value from the `.deb` and replace the other package details. To update a package, edit its existing `info.xml` and add a `<changes>` entry at the top of its `changelog.xml`.
3. Optionally add a PNG at `icons/<bundle-id>.png` for the package list and depiction.
4. From the repository root, run `python build_repo.py` with Python 3.10 or newer. The script writes `Packages`, `Packages.bz2`, `Packages.gz`, `Release`, and `repo.xml`. Run `python build_repo.py --watch` to rebuild while you work when packages, depiction XML, or icons change. Debian packages with Zstandard-compressed control archives need Python 3.14+ or a zstd-capable `tar` on PATH.

The shared views follow the [Reposi3 XML depiction layout](https://github.com/cydia-repo/cydia) and use the local cytyle stylesheet.

To show firmware compatibility, add an optional `<compatibility>` block to the package’s `info.xml`. Set either or both dotted version bounds. The upper bound includes the stated version by default. Set `exclusive="true"` to require a version strictly below it. Use `unsupported` for known unsupported versions outside the range or `unconfirmed` if support is unknown.

```xml
<compatibility>
  <firmware>
    <miniOS>4.3</miniOS>
    <maxiOS exclusive="true">15.0</maxiOS>
    <otherVersions>unsupported</otherVersions>
  </firmware>
</compatibility>
```

The package page links to `depictions/changelog.html?p=<bundle-id>`. That page reads the package’s `changelog.xml`; list releases in the order you want them displayed and include a `<url>` inside a release’s `<changes>` block to link to its upstream notes.

## Edit an index manually

If you edit `Packages` by hand, save it with LF line endings. Regenerate both compressed copies with this command.

```sh
python -c "import bz2, gzip; from pathlib import Path; data = Path('Packages').read_bytes(); assert b'\r' not in data, 'Save Packages with LF line endings'; Path('Packages.bz2').write_bytes(bz2.compress(data)); Path('Packages.gz').write_bytes(gzip.compress(data, mtime=0))"
```

`Release` contains repo metadata, so it needs no update for these edits. A full build regenerates `Packages` from the `.deb` archives. Make manual edits after the last build and stop watch mode while editing.

## Review and publish

1. After building or recompressing the indexes, run `python -m http.server 8000 --bind 127.0.0.1`. Open <http://127.0.0.1:8000/>, follow a package link, and open its changelog. Preview in both browser color schemes.
2. Before committing, run `git status --short` and review the changed files. Include the generated files, the new or updated package archives and depictions, and any icons or other site assets used by the pages.
3. Commit and push your reviewed changes. In **Settings → Pages**, use **Deploy from a branch**, then select **main** and **/ (root)**. The `.nojekyll` file lets Pages serve the raw index and package files. [GitHub Pages publishing settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
4. After deployment, add or refresh the source in Cydia and open the package depiction. Verify HTTPS access and rendering on the iOS 5–6 devices you intend to support.
