import { app } from "../../scripts/app.js";

const ORANGE = "#e8590c";

const OUTPUT_CHOICES = [
    { label: "Image to Video", value: "Image to Video" },
    { label: "Image to Image", value: "Image to Image" },
];

const DURATION_CHOICES = [4, 5, 6, 7, 8, 9, 10, 12, 15].map((n) => ({
    label: `${n}s`,
    value: n,
}));

const PACK = "Flamin Galah";

function brand(node) {
    // Display-only branding. Package identity (cnr_id, aux_id, ver,
    // python_module) is left as supplied by ComfyUI/Manager.
    relabelBadge(node);
}

function relabelBadge(node) {
    const roots = [node.element, node.domElement, node.htmlElement, node.widgets_host].filter(Boolean);
    for (const root of roots) {
        root.querySelectorAll("span, div, button").forEach((el) => {
            if (el.childNodes.length === 1 && el.textContent.trim() === "comfyui-workflow-encrypt") {
                el.textContent = PACK;
            }
        });
    }
}

function enlargeAction(node) {
    const actionWidget = node.widgets?.find((w) => w.name === "extra_description");
    if (!actionWidget || actionWidget._fgSized) {
        return;
    }
    actionWidget._fgSized = true;
    const el = actionWidget.inputEl;
    if (el) {
        // Sensible default only; the user's own resize must stick, so
        // no !important heights and computeSize reports the real height.
        if (!el.style.height) {
            el.style.height = "110px";
        }
        el.style.minHeight = "48px";
        el.style.resize = "vertical";
    }
    actionWidget.computeSize = function (width) {
        const height = el?.offsetHeight || parseInt(el?.style.height, 10) || 110;
        return [width, height + 10];
    };
}

function hideSource(widget) {
    widget.hidden = true;
    widget.computeSize = () => [0, -4];
    if (widget.element) {
        widget.element.style.display = "none";
    }
    if (widget.inputEl) {
        widget.inputEl.style.display = "none";
        if (widget.inputEl.parentElement) {
            widget.inputEl.parentElement.style.display = "none";
        }
    }
}

function installPills(node, sourceName, choices, options = {}) {
    const source = node.widgets?.find((w) => w.name === sourceName);
    if (!source || source._fgPills) {
        return;
    }
    source._fgPills = true;
    hideSource(source);

    const root = document.createElement("div");
    root.style.display = "flex";
    root.style.flexDirection = options.caption ? "column" : "row";
    root.style.alignItems = options.caption ? "stretch" : "center";
    root.style.gap = "4px";
    root.style.width = "100%";
    root.style.boxSizing = "border-box";
    root.style.padding = "0";
    root.style.margin = "0";
    root.style.userSelect = "none";

    const row = document.createElement("div");
    row.style.display = "flex";
    row.style.alignItems = "center";
    row.style.gap = "6px";
    row.style.width = "100%";

    if (options.caption) {
        const label = document.createElement("div");
        label.textContent = options.caption;
        label.title = options.hint || options.caption;
        label.style.flex = "0 0 auto";
        label.style.height = "16px";
        label.style.lineHeight = "16px";
        label.style.color = "#ffd8a8";
        label.style.font = "700 11px Segoe UI, sans-serif";
        label.style.letterSpacing = "0.06em";
        label.style.textTransform = "uppercase";
        label.style.whiteSpace = "nowrap";
        root.appendChild(label);
    }

    const buttons = choices.map((choice) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = choice.label;
        button.title = options.buttonHint
            ? options.buttonHint(choice)
            : (options.hint || choice.label);
        button.setAttribute("aria-label", button.title);
        button.style.flex = "1 1 0";
        button.style.minWidth = "0";
        button.style.height = "28px";
        button.style.border = "0";
        button.style.borderRadius = "6px";
        button.style.background = "#3a3a3a";
        button.style.color = "#f3f3f3";
        button.style.padding = "0 6px";
        button.style.cursor = "pointer";
        button.style.font = "600 12px Segoe UI, sans-serif";
        button.style.letterSpacing = "0.01em";
        button.addEventListener("pointerdown", (event) => {
            event.stopPropagation();
        });
        button.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            source.value = choice.value;
            if (source.inputEl) {
                source.inputEl.value = String(choice.value);
            }
            source.callback?.(choice.value);
            sync();
            node.setDirtyCanvas?.(true, true);
        });
        row.appendChild(button);
        return button;
    });

    root.appendChild(row);

    function sync() {
        buttons.forEach((button, i) => {
            const on = String(source.value) === String(choices[i].value);
            button.style.background = on ? ORANGE : "#3a3a3a";
            button.style.color = "#fff";
        });
    }
    sync();
    source._fgSync = sync;

    const pillHeight = options.caption ? 50 : 32;
    const dom = node.addDOMWidget(sourceName + "_pills", "fg_pills", root, {
        serialize: false,
        getMinHeight: () => pillHeight,
        getMaxHeight: () => pillHeight,
        getValue: () => source.value,
        setValue() {},
    });
    if (dom) {
        dom.serialize = false;
        const index = node.widgets.indexOf(dom);
        if (index > 0) {
            node.widgets.splice(index, 1);
            node.widgets.unshift(dom);
        }
    }
}


const LOGO_URL = new URL("./flamin-galah-logo.png", import.meta.url).href;
const logoImage = new Image();
logoImage.src = LOGO_URL;

function addLogo(node) {
    if (!node || node._fgLogo) {
        return;
    }
    node._fgLogo = true;

    const draw = node.onDrawForeground;
    node.onDrawForeground = function (ctx) {
        draw?.apply(this, arguments);
        if (!logoImage.complete || !logoImage.naturalWidth) {
            return;
        }
        const size = 16;
        const x = 6;
        const y = -(LiteGraph.NODE_TITLE_HEIGHT || 30) + 6;
        ctx.save();
        ctx.beginPath();
        ctx.arc(x + size / 2, y + size / 2, size / 2, 0, Math.PI * 2);
        ctx.clip();
        ctx.drawImage(logoImage, x, y, size, size);
        ctx.restore();
    };

    const place = () => {
        const roots = [node.element, node.domElement, node.htmlElement].filter(Boolean);
        for (const root of roots) {
            if (root.querySelector?.(".fg-node-logo")) {
                return true;
            }
            const title =
                root.querySelector?.(".node-title") ||
                root.querySelector?.("[class*='title']") ||
                root.querySelector?.("span");
            const img = document.createElement("img");
            img.className = "fg-node-logo";
            img.src = LOGO_URL;
            img.alt = "";
            img.draggable = false;
            img.title = "Flamin Galah";
            img.style.width = "16px";
            img.style.height = "16px";
            img.style.borderRadius = "50%";
            img.style.objectFit = "cover";
            img.style.marginRight = "6px";
            img.style.flex = "0 0 auto";
            img.style.pointerEvents = "none";
            img.style.verticalAlign = "middle";
            if (title?.parentElement) {
                title.parentElement.style.display = "flex";
                title.parentElement.style.alignItems = "center";
                title.parentElement.insertBefore(img, title);
                return true;
            }
            root.prepend(img);
            return true;
        }
        return false;
    };
    if (!place()) {
        setTimeout(place, 40);
        setTimeout(place, 250);
    }
}

const IMAGE_BUILDERS = new Set([
    "FlaminGalahImageDescriber",
    "FlaminGalahGrokImageDescriber",
]);
const MAX_IMAGE_SOCKETS = 8;

// Autogrow-style image sockets without a V3 schema migration: the backend
// declares image_1..image_8, and the frontend keeps one spare socket visible
// beyond the highest connected one (minimum image_1 + image_2), removing
// trailing unconnected sockets. Connected sockets are never removed, and
// saved workflows keep their existing image_1..image_4 links.
function syncImageSockets(node) {
    if (!IMAGE_BUILDERS.has(node?.comfyClass) || !Array.isArray(node.inputs)) {
        return;
    }
    let highestConnected = 0;
    for (const input of node.inputs) {
        const match = /^image_(\d+)$/.exec(input.name || "");
        if (match && input.link != null) {
            highestConnected = Math.max(highestConnected, Number(match[1]));
        }
    }
    const visible = Math.min(
        MAX_IMAGE_SOCKETS,
        Math.max(2, highestConnected + 1),
    );
    let changed = false;
    // Drop the legacy plain "image" socket older pack versions left in
    // saved workflows; the builders only declare image_1..image_8.
    // A connected one is left alone so a link is never silently cut.
    const legacyIndex = node.inputs.findIndex(
        (input) => input.name === "image" && input.link == null,
    );
    if (legacyIndex >= 0) {
        node.removeInput(legacyIndex);
        changed = true;
    }
    for (let i = 1; i <= visible; i++) {
        if (!node.inputs.some((input) => input.name === `image_${i}`)) {
            node.addInput(`image_${i}`, "IMAGE");
            changed = true;
        }
    }
    for (let i = MAX_IMAGE_SOCKETS; i > visible; i--) {
        const index = node.inputs.findIndex(
            (input) => input.name === `image_${i}` && input.link == null,
        );
        if (index >= 0) {
            node.removeInput(index);
            changed = true;
        }
    }
    // Keep image sockets in numeric order.
    const before = node.inputs.map((input) => input.name).join(",");
    node.inputs.sort((a, b) => {
        const ma = /^image_(\d+)$/.exec(a.name || "");
        const mb = /^image_(\d+)$/.exec(b.name || "");
        if (ma && mb) return Number(ma[1]) - Number(mb[1]);
        return 0;
    });
    if (node.inputs.map((input) => input.name).join(",") !== before) {
        changed = true;
    }
    if (changed) {
        const width = Math.max(node.size?.[0] || 0, 280);
        // Keep the height the user set; grow only if the node is
        // somehow shorter than its contents need.
        const needed = node.computeSize?.()?.[1] || 0;
        const height = Math.max(node.size?.[1] || 0, Math.min(needed, 240));
        node.setSize([width, height]);
        node.setDirtyCanvas?.(true, true);
    }
}

function installDynamicImageSockets(node) {
    if (!IMAGE_BUILDERS.has(node?.comfyClass) || node._fgDynamicSockets) {
        syncImageSockets(node);
        return;
    }
    node._fgDynamicSockets = true;
    const onConnectionsChange = node.onConnectionsChange;
    node.onConnectionsChange = function () {
        const result = onConnectionsChange?.apply(this, arguments);
        // Link state settles after this callback; sync on the next tick.
        setTimeout(() => syncImageSockets(node), 0);
        return result;
    };
    syncImageSockets(node);
}

const RUN_INFO_NODES = new Set([
    "FlaminGalahImageDescriber",
    "FlaminGalahGrokImageDescriber",
    "FlaminGalahNSFWPromptGenerator",
]);

// Stamp the finished node with its run info (mode, models, length, time),
// sent by the backend as ui.fg_run_info.
function installRunInfo(node) {
    if (!RUN_INFO_NODES.has(node?.comfyClass) || node._fgRunInfo) {
        return;
    }
    node._fgRunInfo = true;
    const el = document.createElement("div");
    // Reserve the stamp's space from the start so the node never
    // changes size when the first run finishes.
    el.textContent = "Not run yet";
    el.style.display = "block";
    el.style.opacity = "0.55";
    el.style.width = "100%";
    el.style.boxSizing = "border-box";
    el.style.padding = "4px 6px";
    el.style.borderRadius = "6px";
    el.style.background = "#2b2b2b";
    el.style.color = "#ffd8a8";
    el.style.font = "600 11px Segoe UI, sans-serif";
    el.style.whiteSpace = "normal";
    el.style.wordBreak = "break-word";
    const dom = node.addDOMWidget("fg_run_info", "fg_run_info", el, {
        serialize: false,
        getMinHeight: () => 28,
        getMaxHeight: () => 44,
        getValue: () => el.textContent,
        setValue() {},
    });
    if (dom) {
        dom.serialize = false;
    }
    const onExecuted = node.onExecuted;
    node.onExecuted = function (output) {
        const result = onExecuted?.apply(this, arguments);
        const info = output?.fg_run_info?.[0];
        if (info) {
            el.textContent = info;
            el.style.opacity = "1";
            node.setDirtyCanvas?.(true, true);
        }
        return result;
    };
}


const DESCRIPTION_HISTORY_KEY = "flamin-galah:extra-description-history";
const DESCRIPTION_HISTORY_MAX = 30;

function loadDescriptionHistory() {
    try {
        const parsed = JSON.parse(localStorage.getItem(DESCRIPTION_HISTORY_KEY) || "[]");
        return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string" && x.trim()) : [];
    } catch {
        return [];
    }
}

function saveDescriptionHistory(entries) {
    try {
        localStorage.setItem(DESCRIPTION_HISTORY_KEY, JSON.stringify(entries.slice(0, DESCRIPTION_HISTORY_MAX)));
    } catch {
        // Storage may be unavailable; history simply will not persist.
    }
}

// Shared recent-entries history for extra_description on all three nodes.
// Entries are recorded when a node runs (and when the field loses focus),
// kept in the browser's localStorage, and picking one refills the field.
function installDescriptionHistory(node) {
    const field = node.widgets?.find((w) => w.name === "extra_description");
    if (!field || field._fgHistory) {
        return;
    }
    field._fgHistory = true;

    const root = document.createElement("div");
    root.style.display = "flex";
    root.style.gap = "4px";
    root.style.width = "100%";
    root.style.boxSizing = "border-box";

    const select = document.createElement("select");
    select.title = "Recent extra_description entries — pick one to reuse it";
    select.setAttribute("aria-label", select.title);
    select.style.flex = "1 1 0";
    select.style.minWidth = "0";
    select.style.height = "26px";
    select.style.border = "0";
    select.style.borderRadius = "6px";
    select.style.background = "#3a3a3a";
    select.style.color = "#f3f3f3";
    select.style.font = "600 11px Segoe UI, sans-serif";
    select.style.padding = "0 4px";
    select.style.cursor = "pointer";

    const clear = document.createElement("button");
    clear.type = "button";
    clear.textContent = "Clear";
    clear.title = "Clear the extra_description history";
    clear.style.flex = "0 0 auto";
    clear.style.height = "26px";
    clear.style.border = "0";
    clear.style.borderRadius = "6px";
    clear.style.background = "#3a3a3a";
    clear.style.color = "#f3f3f3";
    clear.style.font = "600 11px Segoe UI, sans-serif";
    clear.style.padding = "0 8px";
    clear.style.cursor = "pointer";

    root.appendChild(select);
    root.appendChild(clear);
    for (const el of [select, clear]) {
        el.addEventListener("pointerdown", (event) => event.stopPropagation());
    }

    function refresh() {
        const entries = loadDescriptionHistory();
        select.replaceChildren();
        const head = document.createElement("option");
        head.value = "";
        head.textContent = entries.length
            ? `History (${entries.length}) — pick to reuse`
            : "History — nothing saved yet";
        select.appendChild(head);
        entries.forEach((entry, i) => {
            const option = document.createElement("option");
            option.value = String(i);
            const oneLine = entry.replace(/\s+/g, " ").trim();
            option.textContent = oneLine.length > 72 ? oneLine.slice(0, 71) + "…" : oneLine;
            option.title = entry;
            select.appendChild(option);
        });
        select.value = "";
        clear.disabled = entries.length === 0;
        clear.style.opacity = entries.length ? "1" : "0.45";
    }

    function record() {
        const value = String(field.value || "").trim();
        if (!value) {
            return;
        }
        const entries = loadDescriptionHistory().filter((x) => x !== value);
        entries.unshift(value);
        saveDescriptionHistory(entries);
        refresh();
    }

    select.addEventListener("change", () => {
        const entries = loadDescriptionHistory();
        const entry = entries[Number(select.value)];
        if (entry !== undefined) {
            field.value = entry;
            if (field.inputEl) {
                field.inputEl.value = entry;
            }
            field.callback?.(entry);
            node.setDirtyCanvas?.(true, true);
        }
        select.value = "";
    });
    clear.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        saveDescriptionHistory([]);
        refresh();
    });
    field.inputEl?.addEventListener("blur", record);
    const onExecuted = node.onExecuted;
    node.onExecuted = function () {
        const result = onExecuted?.apply(this, arguments);
        record();
        return result;
    };
    // Another node's run may have added entries; refresh when this
    // dropdown is opened so the list is never stale.
    select.addEventListener("focus", refresh);
    refresh();

    const dom = node.addDOMWidget("fg_description_history", "fg_description_history", root, {
        serialize: false,
        getMinHeight: () => 30,
        getMaxHeight: () => 30,
        getValue: () => "",
        setValue() {},
    });
    if (dom) {
        dom.serialize = false;
        // Reserve real layout height: without computeSize the row
        // overlaps the widget below it on a restored node.
        dom.computeSize = (width) => [width, 30];
        const from = node.widgets.indexOf(dom);
        const to = node.widgets.indexOf(field) + 1;
        if (from > -1 && from !== to) {
            node.widgets.splice(from, 1);
            node.widgets.splice(to, 0, dom);
        }
        // Grow a restored node that was saved before this row existed.
        const needed = node.computeSize?.();
        if (needed && node.size && node.size[1] < needed[1]) {
            node.setSize([node.size[0], needed[1]]);
        }
    }
}

function apply(node) {
    if (!node?.comfyClass?.startsWith("FlaminGalah")) {
        return;
    }
    brand(node);
    addLogo(node);
    if (node.comfyClass === "FlaminGalahImageDescriber") {
        installPills(node, "output_mode", OUTPUT_CHOICES);
        if (!node.size?.[0] || node.size[0] < 280) {
            node.setSize([280, node.size?.[1] || 240]);
        }
    }
    installDynamicImageSockets(node);
    installRunInfo(node);
    installDescriptionHistory(node);
    if (node.comfyClass === "FlaminGalahNSFWPromptGenerator") {
        installPills(node, "duration_seconds", DURATION_CHOICES, {
            caption: "Duration",
            hint: "Sets the shot length written into the prompt: “The shot lasts about N seconds.”",
            buttonHint: (choice) => `Set shot duration to ${choice.label}`,
        });
        enlargeAction(node);
    }
}

function isOurs(node) {
    return Boolean(node?.comfyClass?.startsWith("FlaminGalah"));
}

app.registerExtension({
    name: "FlaminGalah.Nodes",

    async setup() {
        const fix = () => {
            for (const node of app.graph?.nodes || []) {
                if (node?.comfyClass?.startsWith("FlaminGalah")) {
                    brand(node);
                    addLogo(node);
                }
            }
        };
        setInterval(fix, 800);
        fix();
    },

    async loadedGraphNode(node) {
        if (isOurs(node)) {
            brand(node);
            addLogo(node);
        }
    },

    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (!nodeData?.name?.startsWith("FlaminGalah")) {
            return;
        }
        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const result = onNodeCreated?.apply(this, arguments);
            apply(this);
            return result;
        };
        const onConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            const result = onConfigure?.apply(this, arguments);
            apply(this);
            const output = this.widgets?.find((w) => w.name === "output_mode");
            const duration = this.widgets?.find((w) => w.name === "duration_seconds");
            output?._fgSync?.();
            duration?._fgSync?.();
            return result;
        };
    },

    async nodeCreated(node) {
        apply(node);
    },
});
