/* XML depiction layout adapted from the Reposi3 structure. */
(function () {
    "use strict";

    function element(tag, text) {
        var node = document.createElement(tag);
        if (text) {
            node.appendChild(document.createTextNode(text));
        }
        return node;
    }

    function textOf(parent, tag) {
        var node = parent.getElementsByTagName(tag)[0];
        return node ? node.textContent.replace(/^\s+|\s+$/g, "") : "";
    }

    function loadXML(url, rootTag, callback) {
        var request = new XMLHttpRequest();
        request.open("GET", url, true);
        request.overrideMimeType("text/xml");
        request.onreadystatechange = function () {
            var root;
            if (request.readyState === 4) {
                root = request.responseXML && request.responseXML.documentElement;
                callback(request.status === 200 && root && root.tagName === rootTag ? root : null);
            }
        };
        request.send(null);
    }

    function validPackageId(id) {
        return /^[a-z0-9][a-z0-9+.-]+$/.test(id);
    }

    function safeWebLink(url) {
        return /^https?:\/\//i.test(url) ? url : "";
    }

    function row(text, href, icon) {
        var link = element("a");
        var wrapper = element("div");
        var content = element("div");
        var image;
        if (href) {
            link.setAttribute("href", href);
        }
        if (icon) {
            image = element("img");
            image.className = "icon";
            image.setAttribute("alt", "");
            image.setAttribute("src", icon);
            image.onerror = function () {
                link.removeChild(image);
            };
            link.appendChild(image);
        }
        content.appendChild(element("label", text));
        wrapper.appendChild(content);
        link.appendChild(wrapper);
        return link;
    }

    function loadCatalog(packages) {
        var loading = packages.firstElementChild;
        loadXML("repo.xml", "repo", function (repo) {
            var entries;
            var count = 0;
            var i;
            var id;
            var icon;
            if (!repo) {
                document.getElementById("status").textContent = "Could not load the package list.";
                return;
            }
            entries = repo.getElementsByTagName("package");
            for (i = 0; i < entries.length; i += 1) {
                id = textOf(entries[i], "id");
                if (validPackageId(id)) {
                    icon = textOf(entries[i], "icon");
                    packages.appendChild(row(
                        textOf(entries[i], "name"),
                        "depictions/?p=" + encodeURIComponent(id),
                        icon === "icons/" + id + ".png" ? icon : ""
                    ));
                    count += 1;
                }
            }
            if (count) {
                packages.removeChild(loading);
            } else {
                document.getElementById("status").textContent = "No packages are available.";
            }
        });
    }

    function queryPackageId() {
        var match = /(?:^|&)p=([^&]*)/.exec(window.location.search.substring(1));
        try {
            return match ? decodeURIComponent(match[1]) : "";
        } catch (error) {
            return "";
        }
    }

    function section(container, title) {
        var group = element("fieldset");
        if (title) {
            container.appendChild(element("label", title));
        }
        container.appendChild(group);
        return group;
    }

    function copyBlock() {
        var block = element("div");
        block.className = "package-copy";
        return block;
    }

    function showPackage(container, info, id) {
        var name = textOf(info, "name");
        var version = textOf(info, "version");
        var descriptions = info.getElementsByTagName("description");
        var details = info.getElementsByTagName("detail");
        var links = info.getElementsByTagName("link");
        var group;
        var block;
        var i;
        var href;

        document.title = name;
        section(container, "").appendChild(row(name, "", "../icons/" + encodeURIComponent(id) + ".png"));

        if (descriptions.length) {
            block = copyBlock();
            for (i = 0; i < descriptions.length; i += 1) {
                block.appendChild(element("p", descriptions[i].textContent));
            }
            section(container, "Description").appendChild(block);
        }

        group = section(container, "Package Details");
        block = copyBlock();
        block.appendChild(element("p", "Package: " + id));
        block.appendChild(element("p", "Version: " + version));
        for (i = 0; i < details.length; i += 1) {
            block.appendChild(element("p", details[i].getAttribute("name") + ": " + details[i].textContent));
        }
        group.appendChild(block);

        for (i = 0; i < links.length; i += 1) {
            href = safeWebLink(textOf(links[i], "url"));
            if (href) {
                group.appendChild(row(textOf(links[i], "name"), href));
            }
        }
    }

    function showChangelog(container, changelog) {
        var versions = changelog ? changelog.getElementsByTagName("changes") : [];
        var i;
        var j;
        var changes;
        var group;
        var block;
        var list;
        var href;
        if (!changelog) {
            block = copyBlock();
            block.appendChild(element("p", "Could not load the changelog."));
            section(container, "Changelog").appendChild(block);
            return;
        }
        if (versions.length) {
            container.appendChild(element("label", "Changelog"));
        }
        for (i = 0; i < versions.length; i += 1) {
            group = section(container, textOf(versions[i], "version"));
            changes = versions[i].getElementsByTagName("change");
            block = copyBlock();
            list = element("ul");
            for (j = 0; j < changes.length; j += 1) {
                list.appendChild(element("li", changes[j].textContent));
            }
            if (changes.length) {
                block.appendChild(list);
                group.appendChild(block);
            }
            href = safeWebLink(textOf(versions[i], "url"));
            if (href) {
                group.appendChild(row("Upstream release notes", href));
            }
        }
    }

    function loadDepiction(status) {
        var id = queryPackageId();
        var panel = status.parentNode;
        var footer = document.getElementById("repo-link");
        var folder;
        if (!validPackageId(id)) {
            status.firstChild.textContent = id ? "Invalid package ID." : "No package selected.";
            return;
        }
        folder = encodeURIComponent(id) + "/";
        loadXML(folder + "info.xml", "package", function (info) {
            var content = document.createDocumentFragment();
            if (!info || textOf(info, "id") !== id) {
                status.firstChild.textContent = "Could not find this package.";
                return;
            }
            showPackage(content, info, id);
            panel.insertBefore(content, footer);
            panel.removeChild(status);
            loadXML(folder + "changelog.xml", "changelog", function (changelog) {
                var history = document.createDocumentFragment();
                showChangelog(history, changelog);
                panel.insertBefore(history, footer);
            });
        });
    }

    var packages = document.getElementById("packages");
    if (packages) {
        loadCatalog(packages);
    } else {
        loadDepiction(document.getElementById("depiction-status"));
    }
}());
