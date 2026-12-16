#target photoshop

// File > Scripts > Browse. Save a layered PSD and a matching Nexus PNG beside the captures.
(function () {
    var width = 1920, height = 1080;
    var captureWidth = 2560 * 0.9;
    var seams = [684, 1331], slant = 192;
    var prefix = "Palworld Screenshot 2026.12.17 - 00.";
    // Keep the native prompts aligned by moving each capture as a single smart object.
    var panels = [
        { name: "Axe",         time: "20.21.25", x: -875, y: -202 },
        { name: "Pickaxe",     time: "19.55.79", x: -273, y: -151 },
        { name: "Fishing Rod", time: "22.17.02", x:  378, y: -156 }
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
        stripe("Outline", 14, "031720", 85);
        stripe("Cyan", 8, "00DFF5", 100);
        stripe("Highlight", 3, "EBFFFF", 100);
        doc.activeLayer = dividers;

        var base = folder + "/Contextual Left Alt " + width + "x" + height;
        var version = 1, psd, png;
        do {
            var path = base + (version === 1 ? "" : " " + version);
            psd = new File(path + ".psd");
            png = new File(path + ".png");
            version++;
        } while (psd.exists || png.exists);
        var options = new PhotoshopSaveOptions();
        options.layers = true;
        options.embedColorProfile = true;
        doc.saveAs(psd, options, false, Extension.LOWERCASE);
        var exportOptions = new PNGSaveOptions();
        exportOptions.compression = 6;
        exportOptions.interlaced = false;
        doc.saveAs(png, exportOptions, true, Extension.LOWERCASE);
        return psd.fsName;
    } finally {
        app.displayDialogs = dialogs;
        app.preferences.rulerUnits = units;
    }

    function sourceFile(dir, panel) {
        return new File(dir + "/" + prefix + panel.time + ".png");
    }

    function addPanel(index) {
        var panel = panels[index];
        var group = doc.layerSets.add();
        group.name = (index + 1) + " - " + panel.name;
        var shot = place(sourceFile(folder, panel), panel.x, panel.y);
        shot.move(group, ElementPlacement.INSIDE);
        shot.name = "Screenshot - " + panel.name;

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

    function place(file, x, y) {
        var d = new ActionDescriptor();
        d.putPath(c("null"), file);
        d.putEnumerated(c("FTcs"), c("QCSt"), c("Qcsa"));
        executeAction(c("Plc "), d, DialogModes.NO);
        var layer = doc.activeLayer;
        // Account for Photoshop's optional automatic fitting on placement.
        var b = layer.bounds;
        var scale = 100 * captureWidth / (b[2].as("px") - b[0].as("px"));
        if (Math.abs(scale - 100) > 0.001) layer.resize(scale, scale, AnchorPosition.MIDDLECENTER);
        b = layer.bounds;
        layer.translate(x - b[0].as("px"), y - b[1].as("px"));
        return layer;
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
