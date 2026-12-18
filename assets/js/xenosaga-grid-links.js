(() => {
    const components = window.dashAgGridComponentFunctions = window.dashAgGridComponentFunctions || {};
    components.XenosagaReferenceLink = ({ value, data, colDef }) => {
        const href = data?.[colDef.field + "_url"];
        if (!href) return value || null;
        return React.createElement("a", { href }, value);
    };
    components.XenosagaPreviewButton = ({ data, setData, colDef }) => {
        if (!data) return null;
        const label = colDef.field === "name" ? data.name : "Details";
        return React.createElement("button", {
            type: "button",
            className: "btn btn-sm btn-link p-0",
            "aria-label": "Details for " + data.name,
            onClick: (event) => {
                // The grid already handles mouse clicks on ability cells.
                if (colDef.field !== "name" || event.detail === 0) setData(true);
            },
        }, label);
    };
})();
