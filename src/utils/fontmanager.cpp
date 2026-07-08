#include "fontmanager.h"
#include "configuration.h"
#include <QApplication>
#include <QFile>
#include <QFontDatabase>
#include <utility>

FontManager&
FontManager::getInstance()
{
  static FontManager fontmanager;
  return fontmanager;
}

FontManager::FontManager()
  : m_dirMgr(DirManager::getInstance())
  , m_config(Configuration::getInstance())
{
}

void
FontManager::loadFonts()
{
  loadUiFonts();
  loadQcf();
}

void
FontManager::loadQcf()
{
  QFontDatabase::addApplicationFont(m_dirMgr.fontsDir().filePath("QCFV1/QCF_BSML.ttf"));
  switch (m_config.qcfVersion()) {
    case 1:
      m_dirMgr.setFontsDir(m_dirMgr.fontsDir().absoluteFilePath("QCFV1"));
      m_qcfFontPrefix = "QCF_P";
      break;
    case 2:
      m_dirMgr.setFontsDir(m_dirMgr.downloadsDir().absolutePath() + "/QCFV2");
      m_qcfFontPrefix = "QCF2";
      break;
    case 4:
      m_dirMgr.setFontsDir(m_dirMgr.downloadsDir().absolutePath() + "/QCFV4");
      m_qcfFontPrefix = "QCF4";
      m_qcfFontSuffix = "_COLOR";
      break;
  }

  // add required fonts
  for (int i = 1; i < 605; i++) {
    QString fontName = pageFontname(i) + ".ttf";

    if (m_config.qcfVersion() != 1 && !m_dirMgr.fontsDir().exists(fontName)) {
      m_config.setQcfVersion(1);
      m_config.sync();
      qFatal("Font file not found: %s, reseting QCF font to v1", qPrintable(m_dirMgr.fontsDir().filePath(fontName)));
    } else
      addQcfPageFont(m_dirMgr.fontsDir().filePath(fontName));
  }
}

void
FontManager::addQcfPageFont(const QString& path)
{
  // v4 tajweed fonts carry their dark (white-base) palette in CPAL slot 1,
  // but Qt only renders slot 0 — swap the slots in-memory on dark themes
  if (m_config.qcfVersion() == 4 && m_config.darkMode()) {
    QFile fontFile(path);
    if (fontFile.open(QIODevice::ReadOnly)) {
      QByteArray data = fontFile.readAll();
      if (swapCpalPalettes(data)) {
        QFontDatabase::addApplicationFontFromData(data);
        return;
      }
      qWarning("CPAL palette swap failed for %s, loading light palette", qPrintable(path));
    }
  }
  QFontDatabase::addApplicationFont(path);
}

bool
FontManager::swapCpalPalettes(QByteArray& font)
{
  const auto u16 = [&font](int off) -> quint16 { return quint16((quint8(font[off]) << 8) | quint8(font[off + 1])); };
  if (font.size() < 12)
    return false;
  const int numTables = u16(4);
  for (int i = 0; i < numTables; i++) {
    const int record = 12 + 16 * i;
    if (record + 16 > font.size())
      return false;
    if (font.mid(record, 4) != QByteArrayLiteral("CPAL"))
      continue;
    // CPAL header: version u16, numPaletteEntries u16, numPalettes u16,
    // numColorRecords u16, colorRecordsArrayOffset u32,
    // then u16 colorRecordIndices[numPalettes]
    const int cpal = int((quint32(u16(record + 8)) << 16) | u16(record + 10));
    if (cpal + 16 > font.size() || u16(cpal + 4) < 2)
      return false;
    const int idx = cpal + 12;
    std::swap(font[idx], font[idx + 2]);
    std::swap(font[idx + 1], font[idx + 3]);
    return true;
  }
  return false;
}

void
FontManager::loadUiFonts()
{
  // ui fonts
  foreach (const QFileInfo& font, m_dirMgr.fontsDir().entryInfoList(QDir::Files))
    QFontDatabase::addApplicationFont(font.absoluteFilePath());
  // set default UI fonts to use
  QStringList uiFonts;
  uiFonts << "Noto Sans Display"
          << "Expo Arabic";
  qApp->setFont(QFont(uiFonts, qApp->font().pointSize()));
}

bool
FontManager::qcfExists(int version)
{
  if (version == 0)
    version = m_config.qcfVersion();
  const QString filename = version == 4 ? "QCFV4/QCF4%0_COLOR.ttf" : "QCFV2/QCF2%0.ttf";
  for (int i = 1; i <= 604; i++) {
    if (!m_dirMgr.downloadsDir().exists(filename.arg(QString::number(i).rightJustified(3, '0'))))
      return false;
  }

  return true;
}

QString
FontManager::pageFontname(int page)
{
  return m_qcfFontPrefix + QString::number(page).rightJustified(3, '0') + m_qcfFontSuffix;
}

QString
FontManager::verseFontname(ConfigurationSchema::VerseType type, int page)
{
  QString fontname;
  switch (type) {
    case ConfigurationSchema::Qcf:
      fontname = pageFontname(page);
      break;
    case ConfigurationSchema::Hafs:
      fontname = "kfgqpc_hafs_uthmanic _script";
      break;
    case ConfigurationSchema::HafsAnnotated:
      fontname = "Emine";
      break;
    case ConfigurationSchema::Warsh:
      fontname = "kfgqpc_warsh_uthmanic_script";
      break;
  }
  return fontname;
}
