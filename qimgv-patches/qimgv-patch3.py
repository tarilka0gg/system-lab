"""qimgv local patch, part 3: folder grid tiles grow to fill the full row width (no wide side margins)."""
import sys
root = sys.argv[1] + "/qimgv/"

def sub(rel, old, new, count=1):
    p = root + rel
    s = open(p, encoding="utf-8-sig").read()
    assert s.count(old) == count, (rel, old[:70], s.count(old))
    open(p, "w", encoding="utf-8").write(s.replace(old, new))

sub("gui/folderview/foldergridview.h",
    "    void setThumbnailSize(int newSize);\n",
    "    void setThumbnailSize(int newSize);\n"
    "    // local patch: user-chosen size; tiles are grown from it to fill the row width\n"
    "    int mBaseSize = 120;\n"
    "    int fittedThumbnailSize(int base);\n"
    "    bool applyFittedSize();\n")

sub("gui/folderview/foldergridview.cpp",
    """void FolderGridView::setThumbnailSize(int newSize) {
    newSize = clamp(newSize, THUMBNAIL_SIZE_MIN, THUMBNAIL_SIZE_MAX);
    mThumbnailSize = newSize;
""",
    """// local patch: how big tiles must be so that whole columns of (at least) the base size fill the width
int FolderGridView::fittedThumbnailSize(int base) {
    if(!thumbnails.count())
        return base;
    qreal l, t, r, b;
    flowLayout->getContentsMargins(&l, &t, &r, &b);
    int avail = (scrollBar->isVisible() ? width() - scrollBar->width() : width()) - static_cast<int>(l + r) - 1;
    int extra = static_cast<int>(thumbnails.at(0)->boundingRect().width()) - thumbnails.at(0)->thumbnailSize();
    if(avail <= 0 || base + extra <= 0)
        return base;
    int cols = qMax(1, avail / (base + extra));
    if(thumbnails.count() < cols) // few items: keep the base size, no stretching
        return base;
    return clamp(avail / cols - extra, THUMBNAIL_SIZE_MIN, THUMBNAIL_SIZE_MAX);
}
bool FolderGridView::applyFittedSize() {
    int fitted = fittedThumbnailSize(mBaseSize);
    if(fitted == mThumbnailSize)
        return false;
    mThumbnailSize = fitted;
    for(int i = 0; i < thumbnails.count(); i++)
        thumbnails.at(i)->setThumbnailSize(fitted);
    updateLayout();
    return true;
}
void FolderGridView::setThumbnailSize(int newSize) {
    newSize = clamp(newSize, THUMBNAIL_SIZE_MIN, THUMBNAIL_SIZE_MAX);
    mBaseSize = newSize;
    newSize = fittedThumbnailSize(newSize);
    mThumbnailSize = newSize;
""")
# zoom steps work on the user's base size, and the saved setting stays the base size
sub("gui/folderview/foldergridview.cpp",
    "    setThumbnailSize(this->mThumbnailSize + ZOOM_STEP);", "    setThumbnailSize(this->mBaseSize + ZOOM_STEP);")
sub("gui/folderview/foldergridview.cpp",
    "    setThumbnailSize(this->mThumbnailSize - ZOOM_STEP);", "    setThumbnailSize(this->mBaseSize - ZOOM_STEP);")
sub("gui/folderview/foldergridview.cpp",
    "    emit thumbnailSizeChanged(mThumbnailSize);", "    emit thumbnailSizeChanged(mBaseSize);")
# refit whenever the scene is fitted (folder loaded, items added/removed, window resized)
sub("gui/folderview/foldergridview.cpp",
    """void FolderGridView::fitSceneToContents() {
""",
    """void FolderGridView::fitSceneToContents() {
    if(applyFittedSize()) // local patch
        loadVisibleThumbnailsDelayed();
""")
print("patched")
