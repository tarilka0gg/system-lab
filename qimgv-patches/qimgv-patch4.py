"""qimgv local patch, part 4: no label space under tiles; folder names drawn as a band on the folder tile."""
import sys
root = sys.argv[1] + "/qimgv/"

def sub(rel, old, new, count=1):
    p = root + rel
    s = open(p, encoding="utf-8-sig").read()
    assert s.count(old) == count, (rel, old[:70], s.count(old))
    open(p, "w", encoding="utf-8").write(s.replace(old, new))

# all grid tiles use the compact style again (no space reserved for labels)
sub("gui/folderview/folderview.cpp",
    "ui->thumbnailGrid->setShowLabels(true); // local patch: label space kept, text only on folders",
    "ui->thumbnailGrid->setShowLabels(false); // local patch: no label space; folder names drawn on the tile", count=2)
sub("gui/folderview/foldergridview.cpp",
    "ThumbnailStyle style = THUMB_NORMAL; // local patch: label space kept, text only on folders",
    "ThumbnailStyle style = THUMB_SIMPLE; // local patch: no label space; folder names drawn on the tile")

# paint: folders get a name band over the bottom of the tile; everything else as upstream
sub("gui/customwidgets/thumbnailwidget.cpp",
    "        if(thumbStyle != THUMB_SIMPLE && thumbnail->info() == \"Folder\") // local patch: folders only\n            drawLabel(painter);\n",
    "        if(thumbnail->info() == \"Folder\") // local patch: folder name band on the tile\n"
    "            drawFolderName(painter);\n"
    "        else if(thumbStyle != THUMB_SIMPLE)\n"
    "            drawLabel(painter);\n")
sub("gui/customwidgets/thumbnailwidget.cpp",
    "void ThumbnailWidget::drawLabel(QPainter *painter) {\n",
    """void ThumbnailWidget::drawFolderName(QPainter *painter) {
    // local patch: semi-transparent band across the bottom of the thumbnail square, folder name centered
    int h = textHeight + 8;
    QRect square(padding + marginX, padding + marginY, mThumbnailSize, mThumbnailSize);
    QRect band(square.left(), square.bottom() - h + 1, square.width(), h);
    painter->fillRect(band, QColor(0, 0, 0, 150));
    drawSingleLineText(painter, band.adjusted(4, 0, -4, 0), thumbnail->name(), QColor(235, 230, 220));
}
void ThumbnailWidget::drawLabel(QPainter *painter) {
""")
sub("gui/customwidgets/thumbnailwidget.h",
    "    void drawLabel(QPainter *painter);\n",
    "    void drawLabel(QPainter *painter);\n    void drawFolderName(QPainter *painter); // local patch\n")
print("patched")
