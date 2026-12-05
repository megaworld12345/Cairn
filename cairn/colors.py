"""Theme palettes (no Qt). Primary accent is green."""
DARK = dict(
    bg="#161616", side="#1e1e1e", rail="#121212", field="#262626", border="#2e2e2e", text="#f3f4f6", muted="#8e8e93",
    accent="#22c55e", accent2="#4ade80", onaccent="#052e16", green="#22c55e",
    soft="#d4d4d8", body="#e4e4e7", handle="#3f3f46",
    hover="rgba(255, 255, 255, 6%)", hoverc=(255, 255, 255, 14), selc=(34, 197, 94, 46),
    code="#86efac", tag="#38bdf8", link="#60a5fa", math="#fbbf24", danger="#f87171",
    edge="#3a3a40", node="#8e8e93", ghost="#52525b", pyg="monokai", mermaid="dark",
)
LIGHT = dict(
    bg="#ffffff", side="#f6f6f7", rail="#eeeef0", field="#ececef", border="#e2e2e6", text="#1c1c1e", muted="#6e6e73",
    accent="#16a34a", accent2="#15803d", onaccent="#ffffff", green="#16a34a",
    soft="#3f3f46", body="#27272a", handle="#c7c7cc",
    hover="rgba(0, 0, 0, 5%)", hoverc=(0, 0, 0, 12), selc=(22, 163, 74, 40),
    code="#15803d", tag="#0369a1", link="#2563eb", math="#b45309", danger="#dc2626",
    edge="#d4d4d8", node="#8e8e93", ghost="#c4c4cc", pyg="default", mermaid="default",
)
THEMES = {"dark": DARK, "light": LIGHT}
FOLDER_COLORS = ["#38bdf8", "#f472b6", "#fbbf24", "#a78bfa", "#fb923c", "#2dd4bf", "#f87171", "#818cf8"]
