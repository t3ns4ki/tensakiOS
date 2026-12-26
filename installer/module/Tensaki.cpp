// SPDX-License-Identifier: GPL-3.0-or-later
#include "Tensaki.h"
#include "Job.h"
#include <QJsonDocument>
#include <QLocale>
#include <QProcess>
#include <QTimer>
#include <QRegularExpression>
#include <utility>
#include <atomic>

static const QString helper = "/usr/lib/tensakios/installer";
class InstallJob final : public Calamares::Job
{
    QByteArray m_request;
    std::atomic<int> m_percent{0};
public:
    explicit InstallJob(QByteArray payload) : m_request(std::move(payload)) {}
    QString prettyName() const override { return "tensakiOS"; }
    QString prettyStatusMessage() const override {
        const int p = m_percent.load();
        if (p >= 98) return tr("Syncing filesystems");
        if (p >= 90) return tr("Installing GRUB");
        if (p >= 81) return tr("Building the initial ramdisk");
        if (p >= 73) return tr("Setting up the keyring, account and desktop");
        if (p >= 65) return tr("Checking the installed desktop");
        if (p >= 42) return tr("Installing packages");
        if (p >= 18) return tr("Downloading and verifying packages");
        if (p >= 13) return tr("Formatting the selected root partition");
        if (p >= 8) return tr("Rechecking the disk and applying the partition plan");
        return tr("Checking clock, keys and package availability");
    }
    Calamares::JobResult exec() override {
        QProcess process;
        process.start("/usr/bin/pkexec", { "--disable-internal-agent", helper, "--apply" });
        if (!process.waitForStarted()) return Calamares::JobResult::error("polkit", process.errorString());
        process.write(m_request);
        m_request.fill(0);
        process.closeWriteChannel();
        QByteArray errors;
        while (process.state() != QProcess::NotRunning) {
            process.waitForReadyRead(1000);
            while (process.canReadLine()) {
                bool ok = false;
                const double value = process.readLine().trimmed().toDouble(&ok);
                if (ok && value >= 0 && value <= 1) { m_percent.store(qRound(value*100)); emit progress(value); }
            }
            errors = (errors + process.readAllStandardError()).right(3072);
        }
        if (process.exitStatus()!=QProcess::NormalExit || process.exitCode()!=0)
            return Calamares::JobResult::error("tensakiOS", QString::fromUtf8(errors).toHtmlEscaped());
        emit progress(1.0);
        return Calamares::JobResult::ok();
    }
};

Tensaki::Tensaki(QObject* parent) : Calamares::QmlViewStep(parent) {}
QString Tensaki::language() const { return QLocale().name().left(2); }
void Tensaki::onActivate() { Calamares::QmlViewStep::onActivate(); emit pageChanged(); emit nextStatusChanged(m_valid); }
void Tensaki::next() { if (m_valid && m_page < 11) { ++m_page; ++m_revision; m_valid=false; emit pageChanged(); } }
void Tensaki::back() { if (m_page>0) { --m_page; ++m_revision; m_valid=false; emit pageChanged(); } }
void Tensaki::setReady(bool valid, const QVariantMap& data) {
    m_data = data;
    m_valid = valid && (m_page != 11 || (!m_data.value("plan").toString().isEmpty()
         && !m_data.value("target").toString().isEmpty()
         && m_data.value("erase").toBool() && m_data.value("loss").toBool()
         && m_data.value("confirm").toString()==m_data.value("target").toString()));
    emit nextStatusChanged(m_valid);
}
QString Tensaki::prettyStatus() const { return m_data.value("plan").toString().toHtmlEscaped().replace("\n","<br/>"); }
void Tensaki::inspect() {
    if (m_inspecting) return;
    m_inspecting = true;
    auto *process = new QProcess(this);
    auto done = [this,process](bool ok) {
        if (!m_inspecting) return;
        m_inspecting = false;
        const QString text = QString::fromUtf8(process->readAllStandardOutput()).trimmed();
        const QString error = QString::fromUtf8(process->readAllStandardError()).trimmed().right(400);
        process->deleteLater();
        emit inventoryReady(ok ? text : QString(), ok ? QString() : (error.isEmpty() ? process->errorString() : error));
    };
    connect(process, &QProcess::finished, this, [done](int code,QProcess::ExitStatus status) {
        done(code == 0 && status == QProcess::NormalExit);
    });
    connect(process, &QProcess::errorOccurred, this, [done](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart) done(false);
    });
    QTimer::singleShot(90000,process,[process] {
        if (process->state() != QProcess::NotRunning) process->kill();
    });
    process->start(helper, {"--inspect"}, QIODevice::ReadOnly);
}
void Tensaki::requestPlan(const QVariantMap& data) {
    if (!isAtEnd()) return;
    setReady(false, {});
    const auto generation = ++m_revision;
    auto *process = new QProcess(this);
    const auto done = [this,process,generation](bool ok) {
        const auto text = QString::fromUtf8(process->readAllStandardOutput()).trimmed();
        auto error = QString::fromUtf8(process->readAllStandardError()).trimmed().right(480);
        if (error.isEmpty() && (!ok || text.isEmpty())) error = tr("Could not inspect the selected disk. Rescan and retry.");
        process->deleteLater();
        if (generation == m_revision && isAtEnd()) emit planReady(ok ? text : QString(), error);
    };
    connect(process,&QProcess::finished,this,[done](int code,QProcess::ExitStatus status) {
        done(code == 0 && status == QProcess::NormalExit);
    });
    connect(process,&QProcess::errorOccurred,this,[done](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart) done(false);
    });
    QTimer::singleShot(30000,process,[process] {
        if (process->state() != QProcess::NotRunning) process->kill();
    });
    process->start(helper, {"--plan"});
    process->write(QJsonDocument::fromVariant(data).toJson(QJsonDocument::Compact));
    process->closeWriteChannel();
}
void Tensaki::terminal(bool network) {
    QProcess::startDetached("/usr/bin/foot", network ? QStringList{"/usr/bin/nmtui"} : QStringList{});
}
void Tensaki::sensitivity(double amount) {
    if (amount >= -1 && amount <= 1)
        QProcess::startDetached("/usr/local/bin/tensaki-live-tools", {"speed", QString::number(amount,'f',2)});
}
void Tensaki::utility(const QString& action, const QVariantMap& data) {
    if (action != "scan" && action != "connect" && action != "status" && action != "logs" && action != "prepare" && action != "view") return;
    auto *process = new QProcess(this);
    connect(process, &QProcess::finished, this, [this,process,action](int code, QProcess::ExitStatus status) {
        bool ok = code == 0 && status == QProcess::NormalExit;
        QByteArray result = ok ? process->readAllStandardOutput() : process->readAllStandardError().right(600);
        emit utilityResult(action, QString::fromUtf8(result).trimmed(), ok);
        process->deleteLater();
    });
    connect(process, &QProcess::errorOccurred, this, [this,process,action](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            emit utilityResult(action, process->errorString(), false);
            process->deleteLater();
        }
    });
    QTimer::singleShot(action == "prepare" ? 195000 : 48000, process, [process]() {
        if (process->state() != QProcess::NotRunning) process->kill();
    });
    process->start("/usr/local/bin/tensaki-live-tools", {action});
    process->write(QJsonDocument::fromVariant(data).toJson(QJsonDocument::Compact));
    process->closeWriteChannel();
}
Calamares::JobList Tensaki::jobs() const {
    if (!m_valid || !isAtEnd()) return {};
    return { Calamares::job_ptr(new InstallJob(QJsonDocument::fromVariant(m_data).toJson(QJsonDocument::Compact))) };
}
CALAMARES_PLUGIN_FACTORY_DEFINITION(TensakiFactory, registerPlugin<Tensaki>(); )
