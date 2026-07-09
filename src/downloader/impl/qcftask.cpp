#include "qcftask.h"

// Base URL for the extras asset repo. NOTE(fork): while the upstream PR for
// QCFV4 assets is pending, the fork build points this at the fork's extras.
static const char* kExtrasBase = "https://github.com/skylight74/quran-companion-extras/raw/qcf-v4-tajweed/";

QcfTask::QcfTask(int page, int version)
  : m_page(page)
  , m_version(version)
{
}

QcfTask::QcfTask(const QcfTask& other)
{
  m_page = other.m_page;
  m_version = other.m_version;
}

QcfTask::QcfTask(const QcfTask&& other)
{
  m_page = other.m_page;
  m_version = other.m_version;
}

QcfTask&
QcfTask::operator=(const QcfTask other)
{
  m_page = other.m_page;
  m_version = other.m_version;
  return *this;
}

QString
QcfTask::filename() const
{
  const QString num = QString::number(m_page).rightJustified(3, '0');
  return m_version == 4 ? "QCFV4/QCF4" + num + "_COLOR.ttf" : "QCFV2/QCF2" + num + ".ttf";
}

QUrl
QcfTask::url() const
{
  return QUrl::fromEncoded((kExtrasBase + filename()).toLatin1());
}

QFileInfo
QcfTask::destination() const
{
  return QFileInfo(m_downloadsDir.absoluteFilePath(filename()));
}
