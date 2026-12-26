// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/QmlViewStep.h"

class PLUGINDLLEXPORT Tensaki : public Calamares::QmlViewStep
{
    Q_OBJECT
    Q_PROPERTY(int page READ page NOTIFY pageChanged)
    Q_PROPERTY(QString language READ language NOTIFY pageChanged)
public:
    explicit Tensaki(QObject* parent = nullptr);
    QString prettyName() const override { return "tensakiOS"; }
    int page() const { return m_page; }
    QString language() const;
    QObject* getConfig() override { return this; }
    bool isNextEnabled() const override { return m_valid; }
    bool isAtBeginning() const override { return m_page == 0; }
    bool isAtEnd() const override { return m_page == 11; }
    void next() override;
    void back() override;
    void onActivate() override;
    QString prettyStatus() const override;
    Calamares::JobList jobs() const override;
    Q_INVOKABLE void setReady(bool valid, const QVariantMap& data);
    Q_INVOKABLE void inspect();
    Q_INVOKABLE void utility(const QString& action, const QVariantMap& data);
    Q_INVOKABLE void terminal(bool network);
    Q_INVOKABLE void sensitivity(double amount);
    Q_INVOKABLE void requestPlan(const QVariantMap& data);
signals:
    void pageChanged();
    void planReady(const QString& text, const QString& error);
    void utilityResult(const QString& action, const QString& result, bool ok);
    void inventoryReady(const QString& json, const QString& error);
private:
    quint64 m_revision = 0;
    bool m_inspecting = false;
    int m_page = 0;
    bool m_valid = false;
    QVariantMap m_data;
};
CALAMARES_PLUGIN_FACTORY_DECLARATION(TensakiFactory)
