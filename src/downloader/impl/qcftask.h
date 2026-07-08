#ifndef QCFTASK_H
#define QCFTASK_H

#include <downloader/downloadtask.h>
#include <utils/dirmanager.h>

class QcfTask : public DownloadTask
{
public:
  QcfTask(int page, int version = 2);
  QcfTask(const QcfTask& other);
  QcfTask(const QcfTask&& other);

  QcfTask& operator=(const QcfTask other);

  QUrl url() const override;
  QFileInfo destination() const override;

private:
  QString filename() const;

  const QDir& m_downloadsDir = DirManager::getInstance().downloadsDir();
  int m_page;
  int m_version;
};

#endif // QCFTASK_H
