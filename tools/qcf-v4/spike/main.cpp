// Renders QCF glyph lines with a given page font to a PNG and asserts:
//  - light mode: >= 4 distinct color clusters and a dark base cluster
//  - --dark (CPAL palettes 0/1 swapped): base cluster is light
#include <QFile>
#include <QFontDatabase>
#include <QGuiApplication>
#include <QImage>
#include <QMap>
#include <QPainter>
#include <QTextDocument>

static quint16
u16(const QByteArray& b, int off)
{
  return quint16((quint8(b[off]) << 8) | quint8(b[off + 1]));
}

static quint32
u32(const QByteArray& b, int off)
{
  return (quint32(u16(b, off)) << 16) | u16(b, off + 2);
}

// Swap CPAL palettes 0 and 1 by swapping their entries in colorRecordIndices.
// CPAL header: version u16, numPaletteEntries u16, numPalettes u16,
// numColorRecords u16, colorRecordsArrayOffset u32, u16 colorRecordIndices[numPalettes]
static bool
swapCpalPalettes(QByteArray& font)
{
  if (font.size() < 12)
    return false;
  const int numTables = u16(font, 4);
  for (int i = 0; i < numTables; ++i) {
    const int rec = 12 + 16 * i;
    if (rec + 16 > font.size())
      return false;
    if (font.mid(rec, 4) != QByteArrayLiteral("CPAL"))
      continue;
    const int cpal = int(u32(font, rec + 8));
    if (cpal + 16 > font.size() || u16(font, cpal + 4) < 2)
      return false;
    const int idx = cpal + 12;
    char tmp[2] = { font[idx], font[idx + 1] };
    font[idx] = font[idx + 2];
    font[idx + 1] = font[idx + 3];
    font[idx + 2] = tmp[0];
    font[idx + 3] = tmp[1];
    return true;
  }
  return false;
}

int
main(int argc, char* argv[])
{
  QGuiApplication app(argc, argv);
  const QStringList args = app.arguments();
  if (args.size() < 4) {
    qCritical("usage: qcf4-spike <font.ttf> <glyphs.txt> <out.png> [--dark]");
    return 2;
  }
  const bool dark = args.contains("--dark");

  QFile ff(args[1]);
  ff.open(QIODevice::ReadOnly);
  QByteArray fontData = ff.readAll();
  if (dark && !swapCpalPalettes(fontData)) {
    qCritical("CPAL swap failed");
    return 1;
  }
  const int fontId = QFontDatabase::addApplicationFontFromData(fontData);
  const QStringList fams = QFontDatabase::applicationFontFamilies(fontId);
  if (fams.isEmpty()) {
    qCritical("font failed to load");
    return 1;
  }
  qInfo("family: %s", qPrintable(fams.first()));

  QFile gf(args[2]);
  gf.open(QIODevice::ReadOnly | QIODevice::Text);
  QString body;
  for (const QString& l : QString::fromUtf8(gf.readAll()).split('\n')) {
    const QString line = l.trimmed();
    if (line.isEmpty() || line.contains("frame") || line.contains("bsml"))
      continue;
    body += QString(line).remove(':') + "\n";
  }

  QTextDocument doc;
  doc.setDefaultFont(QFont(fams.first(), 28));
  doc.setPlainText(body);
  QImage img(doc.size().toSize().expandedTo(QSize(64, 64)), QImage::Format_ARGB32);
  img.fill(dark ? QColor(30, 30, 30) : Qt::white);
  QPainter p(&img);
  doc.drawContents(&p);
  p.end();
  img.save(args[3]);

  // color clustering: quantize non-background pixels to 3 bits/channel
  QMap<int, int> clusters;
  const QRgb bg = img.pixel(0, 0);
  for (int y = 0; y < img.height(); ++y)
    for (int x = 0; x < img.width(); ++x) {
      const QRgb c = img.pixel(x, y);
      if (c == bg || qAlpha(c) == 0)
        continue;
      clusters[((qRed(c) >> 5) << 6) | ((qGreen(c) >> 5) << 3) | (qBlue(c) >> 5)]++;
    }
  int dominant = 0, dominantCount = 0;
  for (auto it = clusters.begin(); it != clusters.end(); ++it)
    if (it.value() > dominantCount) {
      dominantCount = it.value();
      dominant = it.key();
    }
  const int lum = ((dominant >> 6) & 7) + ((dominant >> 3) & 7) + (dominant & 7);
  qInfo("clusters=%lld dominant-luma=%d (0..21)", qint64(clusters.size()), lum);

  if (clusters.size() < 4) {
    qCritical("FAIL: expected >=4 color clusters (tajweed colors), got %lld", qint64(clusters.size()));
    return 1;
  }
  if (!dark && lum > 9) {
    qCritical("FAIL: light-mode base letters are not dark");
    return 1;
  }
  if (dark && lum < 12) {
    qCritical("FAIL: dark-mode base letters are not light");
    return 1;
  }
  qInfo("PASS");
  return 0;
}
