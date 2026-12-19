
(function () {
    const API = "/administration/api";
    const root = document.getElementById("filemanager");
    if (!root) return;

    let current = "";

    async function api(method, endpoint, opts = {}) {
        const headers = { "X-Admin-Request": "1" };
        let body;
        if (opts.raw) {
            body = opts.raw;
        } else if (opts.body) {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify(opts.body);
        }
        const qs = opts.query ? "?" + new URLSearchParams(opts.query) : "";
        const res = await fetch(API + endpoint + qs, {
            method, headers, body, credentials: "same-origin",
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || res.statusText);
        return data;
    }

    function el(tag, props = {}, ...children) {
        const node = document.createElement(tag);
        Object.assign(node, props);
        node.append(...children);
        return node;
    }

    async function run(action) {
        try {
            await action();
            await load();
        } catch (err) {
            alert(err.message);
        }
    }

    async function load() {
        const data = await api("GET", "/list", { query: { path: current } });
        current = data.path;
        render(data);
    }

    function render(data) {
        root.replaceChildren();

        const head = el("div", {}, el("strong", {}, "/" + current));
        if (current) {
            const up = el("button", { textContent: "⬆ Up" });
            up.onclick = () => {
                current = current.split("/").slice(0, -1).join("/");
                load().catch((e) => alert(e.message));
            };
            head.prepend(up, " ");
        }
        root.append(head);

        const list = el("table", { style: "width:100%;border-collapse:collapse" });
        if (!data.entries.length) {
            list.append(el("tr", {}, el("td", {}, el("em", {}, "Leer"))));
        }
        for (const e of data.entries) {
            const label = e.type === "dir"
                ? el("a", { href: "#", textContent: "📁 " + e.name })
                : el("a", { href: e.url, target: "_blank", textContent: "📄 " + e.name });
            if (e.type === "dir") {
                label.onclick = (ev) => {
                    ev.preventDefault();
                    current = (current ? current + "/" : "") + e.name;
                    load().catch((err) => alert(err.message));
                };
            }
            const del = el("button", { textContent: "Delete" });
            del.onclick = () => {
                if (!confirm(`„${e.name}“ Delete?`)) return;
                run(() => api("POST", "/delete", { body: { path: current, name: e.name } }));
            };
            list.append(el("tr", {}, el("td", {}, label), el("td", { style: "text-align:right" }, del)));
        }
        root.append(list);

        const dirName = el("input", { placeholder: "new-directory" });
        const dirBtn = el("button", { textContent: "Create directory" });
        dirBtn.onclick = () => run(() =>
            api("POST", "/mkdir", { body: { path: current, name: dirName.value } }));
        root.append(el("p", {}, dirName, " ", dirBtn));

        const file = el("input", { type: "file" });
        const upBtn = el("button", { textContent: "Upload" });
        upBtn.onclick = () => {
            if (!file.files[0]) return alert("Please choose a file.");
            run(() => api("POST", "/upload", {
                query: { path: current, name: file.files[0].name },
                raw: file.files[0],
            }));
        };
        root.append(el("p", {}, file, " ", upBtn));

        const fname = el("input", { placeholder: "site.html" });
        const content = el("textarea", { rows: 8, style: "width:100%", placeholder: "<!doctype html>…" });
        const saveBtn = el("button", { textContent: "Save file" });
        saveBtn.onclick = () => run(() =>
            api("POST", "/save", { body: { path: current, name: fname.value, content: content.value } }));
        root.append(el("p", {}, fname), content, el("p", {}, saveBtn));
    }

    load().catch((err) => {
        root.textContent = "Error: " + err.message;
    });
})();