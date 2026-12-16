#target photoshop

// File > Scripts > Browse. The layered PSD is saved beside the three original PNGs.
(function () {
    var width = 2640, height = 1100;
    var seams = [952, 1864], slant = 264;
    var promptY = 605, promptScale = 118;
    var prefix = "Palworld Screenshot 2026.12.17 - 00.";
    // Prompt rectangles are measured on the original 2560 x 1440 frames.
    var panels = [
        { name: "Axe",         time: "20.21.25", x: -824, box: [1323, 814, 247, 54], shift: -10, gamma: 0.41 },
        { name: "Pickaxe",     time: "19.55.79", x:  -55, box: [1317, 758, 303, 54], shift:  20, gamma: 0.44 },
        { name: "Fishing Rod", time: "22.17.02", x:  872, box: [1316, 763, 341, 54], shift:  19, gamma: 0.85 }
    ];

    var c = charIDToTypeID, s = stringIDToTypeID;
    var doc;
    var folder = new Folder("~/Videos/NVIDIA/Palworld/su_tools");
    if (!sourceFile(folder, panels[0]).exists) {
        folder = Folder.selectDialog("Select the folder containing the three Palworld screenshots");
        if (!folder) return;
    }
    for (var i = 0; i < panels.length; i++) {
        var file = sourceFile(folder, panels[i]);
        if (!file.exists) throw new Error("Missing screenshot: " + file.fsName);
    }

    var units = app.preferences.rulerUnits, dialogs = app.displayDialogs;
    try {
        app.preferences.rulerUnits = Units.PIXELS;
        app.displayDialogs = DialogModes.NO;
        doc = app.documents.add(width, height, 72, "Contextual Left Alt", NewDocumentMode.RGB,
            DocumentFill.TRANSPARENT, 1, BitsPerChannelType.EIGHT, "sRGB IEC61966-2.1");
        var blank = doc.activeLayer;
        for (i = panels.length - 1; i >= 0; i--) addPanel(i);
        blank.remove();
        var dividers = doc.layerSets.add();
        dividers.name = "Dividers";
        stripe("Outline", 18, "031720", 85);
        stripe("Cyan", 10, "00DFF5", 100);
        stripe("Highlight", 4, "EBFFFF", 100);
        doc.activeLayer = dividers;

        var output = new File(folder + "/Contextual Left Alt.psd");
        for (var version = 2; output.exists; version++) {
            output = new File(folder + "/Contextual Left Alt " + version + ".psd");
        }
        var options = new PhotoshopSaveOptions();
        options.layers = true;
        options.embedColorProfile = true;
        doc.saveAs(output, options, false, Extension.LOWERCASE);
        return output.fsName;
    } finally {
        app.displayDialogs = dialogs;
        app.preferences.rulerUnits = units;
    }

    function sourceFile(dir, panel) {
        return new File(dir + "/" + prefix + panel.time + ".png");
    }

    function addPanel(index) {
        var panel = panels[index], box = panel.box;
        var y = promptY - box[1] - box[3] / 2;
        var group = doc.layerSets.add();
        group.name = (index + 1) + " - " + panel.name;
        var shot = place(sourceFile(folder, panel), panel.x, y);
        shot.move(group, ElementPlacement.INSIDE);
        shot.name = "Screenshot - " + panel.name;
        var prompt = promptCopy(shot, panel.x + box[0], y + box[1], box[2], box[3], panel.shift);
        prompt.link(shot);
        addContrast(panel.gamma);

        var left = index === 0 ? 0 : seams[index - 1];
        var right = index === seams.length ? width : seams[index];
        doc.activeLayer = group;
        var path = doc.pathItems.add("Panel frame", [quad(left, right,
            right === width ? width : right - slant, left === 0 ? 0 : left - slant)]);
        path.select();
        var what = new ActionReference();
        what.putClass(c("Path"));
        var at = new ActionReference();
        at.putEnumerated(c("Path"), c("Path"), s("vectorMask"));
        var use = new ActionReference();
        use.putEnumerated(c("Path"), c("Ordn"), c("Trgt"));
        var mask = new ActionDescriptor();
        mask.putReference(c("null"), what);
        mask.putReference(c("At  "), at);
        mask.putReference(c("Usng"), use);
        executeAction(c("Mk  "), mask, DialogModes.NO);
        path.remove();
    }

    function moveTo(layer, x, y) {
        var b = layer.bounds;
        layer.translate(x - b[0].as("px"), y - b[1].as("px"));
    }

    function place(file, x, y) {
        var d = new ActionDescriptor();
        d.putPath(c("null"), file);
        d.putEnumerated(c("FTcs"), c("QCSt"), c("Qcsa"));
        executeAction(c("Plc "), d, DialogModes.NO);
        var layer = doc.activeLayer;
        // Photoshop can auto-fit a placed image to the shorter canvas.
        var b = layer.bounds;
        var scale = 100 * 2560 / (b[2].as("px") - b[0].as("px"));
        if (Math.abs(scale - 100) > 0.001) layer.resize(scale, scale, AnchorPosition.MIDDLECENTER);
        moveTo(layer, x, y);
        return layer;
    }

    function promptCopy(shot, x, y, w, h, shift) {
        var prompt = shot.duplicate();
        doc.activeLayer = prompt;
        prompt.name = "Interaction prompt";
        doc.selection.select([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]);
        var mask = new ActionDescriptor();
        mask.putClass(c("Nw  "), c("Chnl"));
        var channel = new ActionReference();
        channel.putEnumerated(c("Chnl"), c("Chnl"), c("Msk "));
        mask.putReference(c("At  "), channel);
        mask.putEnumerated(c("Usng"), c("UsrM"), c("RvlS"));
        executeAction(c("Mk  "), mask, DialogModes.NO);
        prompt.resize(promptScale, promptScale, AnchorPosition.MIDDLECENTER);
        var bounds = prompt.bounds;
        var scaledWidth = bounds[2].as("px") - bounds[0].as("px");
        var scaledHeight = bounds[3].as("px") - bounds[1].as("px");
        moveTo(prompt, Math.round(x + shift + (w - scaledWidth) / 2),
            Math.round(promptY - scaledHeight / 2));
        return prompt;
    }

    function addContrast(gamma) {
        var channel = new ActionReference();
        channel.putEnumerated(c("Chnl"), c("Chnl"), c("Cmps"));
        var levels = new ActionDescriptor();
        levels.putReference(c("Chnl"), channel);
        levels.putDouble(c("Gmm "), gamma);
        var input = new ActionList();
        input.putInteger(0);
        input.putInteger(237);
        levels.putList(c("Inpt"), input);
        var channels = new ActionList();
        channels.putObject(c("LvlA"), levels);
        var adjustment = new ActionDescriptor();
        adjustment.putList(c("Adjs"), channels);
        var layer = new ActionDescriptor();
        layer.putObject(c("Type"), c("Lvls"), adjustment);
        layer.putBoolean(c("Grup"), true);
        makeLayer(c("AdjL"), layer);
        doc.activeLayer.name = "Prompt contrast";
    }

    function quad(topLeft, topRight, bottomRight, bottomLeft) {
        var points = [[topLeft, 0], [topRight, 0], [bottomRight, height], [bottomLeft, height]];
        var corners = [];
        for (var i = 0; i < points.length; i++) {
            var p = new PathPointInfo();
            p.kind = PointKind.CORNERPOINT;
            p.anchor = p.leftDirection = p.rightDirection = points[i];
            corners.push(p);
        }
        var path = new SubPathInfo();
        path.closed = true;
        path.operation = ShapeOperation.SHAPEADD;
        path.entireSubPath = corners;
        return path;
    }

    function stripe(name, size, hex, opacity) {
        var paths = [], r = size / 2;
        for (var i = 0; i < seams.length; i++) {
            var x = seams[i];
            paths.push(quad(x - r, x + r, x - slant + r, x - slant - r));
        }
        var path = doc.pathItems.add(name, paths);
        path.select();
        var color = new SolidColor();
        color.rgb.hexValue = hex;
        var rgb = new ActionDescriptor();
        rgb.putDouble(c("Rd  "), color.rgb.red);
        rgb.putDouble(c("Grn "), color.rgb.green);
        rgb.putDouble(c("Bl  "), color.rgb.blue);
        var fill = new ActionDescriptor();
        fill.putObject(c("Clr "), c("RGBC"), rgb);
        var layer = new ActionDescriptor();
        layer.putObject(c("Type"), s("solidColorLayer"), fill);
        makeLayer(s("contentLayer"), layer);
        path.remove();
        doc.activeLayer.name = name;
        doc.activeLayer.opacity = opacity;
    }

    function makeLayer(type, settings) {
        var ref = new ActionReference();
        ref.putClass(type);
        var make = new ActionDescriptor();
        make.putReference(c("null"), ref);
        make.putObject(c("Usng"), type, settings);
        executeAction(c("Mk  "), make, DialogModes.NO);
    }
})();
