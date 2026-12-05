"""Patch qimgv 1.0.2: no labels in the folder grid; folders show a preview of their first image."""
import sys, os
root = sys.argv[1]

def edit(rel, pairs):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8-sig").read()
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:60], s.count(old))
        s = s.replace(old, new)
    open(p, "w", encoding="utf-8").write(s)

# 1) folder grid: never draw file-name labels (folders still shown in "extended + folders" mode)
p = os.path.join(root, "qimgv/gui/folderview/folderview.cpp")
s = open(p, encoding="utf-8-sig").read()
old = "ui->thumbnailGrid->setShowLabels((settings->folderViewMode() != FV_SIMPLE));"
assert s.count(old) == 2, s.count(old)
s = s.replace(old, "ui->thumbnailGrid->setShowLabels(false); // local patch: no file names in the grid")
open(p, "w", encoding="utf-8").write(s)

# 2) folder tiles: preview of the first picture inside (one subfolder level deep), small folder badge
edit("qimgv/components/directorypresenter.cpp", [
    ('#include "directorypresenter.h"\n',
     '''#include "directorypresenter.h"
#include <QDir>
#include <QPointer>
#include <QThreadPool>
#include <QRegularExpression>
#include <QCoreApplication>
#include "components/thumbnailer/thumbnailerrunnable.h"

// local patch: first supported image in a folder (by name), else one subfolder level down
static QString firstImageIn(const QString &dir, const QRegularExpression &re, int depth) {
    QDir d(dir);
    const QStringList files = d.entryList(QDir::Files | QDir::Readable, QDir::Name);
    for(const QString &f : files)
        if(re.match(f).hasMatch())
            return d.filePath(f);
    if(depth > 0) {
        const QStringList subs = d.entryList(QDir::Dirs | QDir::NoDotAndDotDot | QDir::Readable, QDir::Name);
        for(const QString &sub : subs) {
            QString r = firstImageIn(d.filePath(sub), re, depth - 1);
            if(!r.isEmpty())
                return r;
        }
    }
    return QString();
}
'''),
    ('''            // ^----------------------------------------------------------------
            view->setThumbnail(i, thumb);
''',
     '''            // ^----------------------------------------------------------------
            view->setThumbnail(i, thumb);
            // local patch: replace the folder icon with a preview of its first picture (in the background)
            {
                QPointer<DirectoryPresenter> self(this);
                QString dirPath = model->dirPathAt(i);
                QString dirName = model->dirNameAt(i);
                QImage badge = pixmap->toImage().scaled(qMax(16, size / 4), qMax(16, size / 4),
                                                        Qt::KeepAspectRatio, Qt::SmoothTransformation);
                QRegularExpression re("^" + settings->supportedFormatsRegex() + "$",
                                      QRegularExpression::CaseInsensitiveOption);
                QThreadPool::globalInstance()->start([self, dirPath, dirName, size, crop, badge, re]() {
                    QString img = firstImageIn(dirPath, re, 1);
                    if(img.isEmpty())
                        return;
                    static ThumbnailCache folderPreviewCache;
                    std::shared_ptr<Thumbnail> t = ThumbnailerRunnable::generate(&folderPreviewCache, img, size, crop, false);
                    if(!t || !t->pixmap() || t->pixmap()->isNull())
                        return;
                    QImage preview = t->pixmap()->toImage().convertToFormat(QImage::Format_ARGB32_Premultiplied);
                    {
                        QPainter p(&preview);
                        int m = qMax(2, preview.width() / 40);
                        p.drawImage(m, preview.height() - badge.height() - m, badge);
                    }
                    QMetaObject::invokeMethod(qApp, [self, dirPath, dirName, size, preview]() {
                        if(!self || !self->model || !self->view)
                            return;
                        for(int j = 0; j < self->model->dirCount(); j++) {
                            if(self->model->dirPathAt(j) == dirPath) {
                                auto pm = std::make_shared<QPixmap>(QPixmap::fromImage(preview));
                                pm->setDevicePixelRatio(qApp->devicePixelRatio());
                                self->view->setThumbnail(j, std::make_shared<Thumbnail>(dirName, "Folder", size, pm));
                                break;
                            }
                        }
                    }, Qt::QueuedConnection);
                });
            }
'''),
])
print("patched")
