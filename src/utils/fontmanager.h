#ifndef FONTMANAGER_H
#define FONTMANAGER_H

#include "configuration.h"
#include "dirmanager.h"
#include <QByteArray>
#include <QString>
#include <utils/configurationschema.h>

class FontManager
{
public:
  static FontManager& getInstance();
  QString pageFontname(int page);
  QString verseFontname(ConfigurationSchema::VerseType type, int page);
  void loadFonts();
  /**
   * @brief checks whether all page font files for the given QCF version exist
   * @param version - QCF version to check (2 or 4), 0 checks the active version
   */
  bool qcfExists(int version = 0);

private:
  FontManager();
  void loadQcf();
  void loadUiFonts();
  void addQcfPageFont(const QString& path);
  static bool swapCpalPalettes(QByteArray& font);
  Configuration& m_config;
  DirManager& m_dirMgr;
  QString m_qcfFontPrefix;
  QString m_qcfFontSuffix;
};

#endif // FONTMANAGER_H
