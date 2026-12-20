#target photoshop

// Apply to the titled, three-callout revision. Coordinates use the same half-scale grid as Build.jsx.
(function () {
    var c = charIDToTypeID, s = stringIDToTypeID, white = "FAFAFC";
    var doc, layout;
    var aim = 306, mount = 698, tools = 536, offset = 88;
    var units = app.preferences.rulerUnits, dialogs = app.displayDialogs;

    #include "GuideLayers.jsxinc"

    function backdrop() {
        for (var i = 0; i < doc.layerSets.length; i++) {
            var g = doc.layerSets[i];
            if (/^04\s*\/\s*Backdrop$/.test(g.name)) return g;
        }
        throw Error("Missing 04 / Backdrop.");
    }

    function fitBackdrop() {
        // Gradient fills already follow the canvas. Only the four vector masks use thumbnail coordinates.
        var facets = backdrop().artLayers;
        var bounds = facets.getByName("Facet 4").bounds;
        if (bounds[1].as("px") === 0 && bounds[3].as("px") === 2160) return;
        if (bounds[1].as("px") !== 540 || bounds[3].as("px") !== 1620) {
            throw Error("Expected the 1920 x 1080 backdrop centered on the 4K canvas.");
        }
        for (var i = 1; i <= 4; i++) {
            var layer = facets.getByName("Facet " + i);
            var b = layer.bounds;
            layer.resize(200, 200, AnchorPosition.TOPLEFT);
            layer.translate(b[0].as("px") - 1920, b[1].as("px") - 1080);
        }
    }

    function copyLayer(layer, dest) {
        var copy = layer.duplicate(dest, ElementPlacement.INSIDE);
        copy.name = layer.name;
        copy.visible = true;
        return copy;
    }

    function callout(name, label, y) {
        var block = group(layout, label);
        var icons = doc.layerSets.getByName("Buttons").layerSets.getByName(name).artLayers;
        var buttons = group(block, "Buttons");
        for (var k = icons.length - 1; k >= 0; k--) copyLayer(icons[k], buttons);
        var divider = buttons.artLayers.getByName("Divider").bounds;
        var dy = 2 * y - (divider[1].as("px") + divider[3].as("px")) / 2;
        var lines = doc.layerSets.getByName("EN").layerSets.getByName(name).artLayers;
        for (var i = 0; i < lines.length; i++) {
            if (lines[i].visible) copyLayer(lines[i], block);
        }
        block.translate(0, dy);
    }

    function controller(ps) {
        var platform = ps ? "PlayStation" : "Xbox";
        var g = group(layout, platform);
        var image = doc.layerSets.getByName(platform).artLayers.getByName(ps ? "DualSense" : "Xbox");
        copyLayer(image, g).translate(0, 2 * offset);
        var p = group(g, "Pointers");
        leader(p, "Aim", 544, aim, 602, 696, 260 + offset);
        if (ps) {
            leader(p, "Stick contrast", 307, mount, 568, 840, 610 + offset, true);
            leader(p, "Stick", 306, mount, 568, 840, 610 + offset);
            leader(p, "Triangle contrast", 1391, tools, 1314, 1214, 400 + offset, true);
            leader(p, "Triangle", 1392, tools, 1314, 1214, 400 + offset);
        } else {
            leader(p, "Stick", 306, mount, 530, 752, 460 + offset);
            leader(p, "Y", 1392, tools, 1300, 1194, 401 + offset);
        }
        return g;
    }

    function compose() {
        fitBackdrop();
        var title = doc.artLayers.getByName("SMART UTILITIES Gamepad support");
        layout = group(doc, "Gamepad support");
        var xbox = controller(false), ps = controller(true);
        callout("Tools and weapons", "Contextual Smart Tool", tools);
        callout("Smart Mount - Xbox", "Smart Mount", mount);
        callout("Grapple", "Quick Grapple", aim);
        title.move(layout, ElementPlacement.INSIDE);
        title.textItem.leading = UnitValue(88, "pt");
        title.translate(0, 144 - title.bounds[1].as("px"));
        layout.move(doc.layerSets.getByName("Button library"), ElementPlacement.PLACEAFTER);

        var originals = ["Button library", "Buttons", "EN", "FR", "Xbox", "PlayStation"];
        for (var i = 0; i < originals.length; i++) doc.layerSets.getByName(originals[i]).visible = false;
        ps.visible = false;
        doc.layerComps.add("Gamepad support - Xbox", "", false, false, true);
        xbox.visible = false;
        ps.visible = true;
        doc.layerComps.add("Gamepad support - PlayStation", "", false, false, true);
        doc.layerComps.getByName("Gamepad support - Xbox").apply();
        var rows = [aim, mount, tools];
        for (i = 0; i < rows.length; i++) doc.guides.add(Direction.HORIZONTAL, UnitValue(2 * rows[i], "px"));
        app.runMenuItem(s("toggleGuides"));
        doc.activeLayer = layout;
        executeAction(s("collapseAllGroupsEvent"), new ActionDescriptor(), DialogModes.NO);
    }

    try {
        app.preferences.rulerUnits = Units.PIXELS;
        app.displayDialogs = DialogModes.NO;
        if (!app.documents.length) throw Error("Open the titled controls PSD first.");
        var source = app.activeDocument;
        if (source.width.as("px") !== 3840 || source.height.as("px") !== 2160) {
            throw Error("Open the titled 3840 x 2160 controls PSD first.");
        }
        doc = source.duplicate("Smart Utilities - Gamepad support");
        compose();
    } catch (error) {
        if (doc) doc.close(SaveOptions.DONOTSAVECHANGES);
        throw error;
    } finally {
        app.displayDialogs = dialogs;
        app.preferences.rulerUnits = units;
    }
}());
