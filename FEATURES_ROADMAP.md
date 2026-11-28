# PARADOX 404 / NEXUS — Feature Centers Roadmap

This document records the agreed navigation grouping for the 16 planned additions.
It does not claim that the feature engines are implemented.

## Main menu policy

Keep the existing eight main-menu sections exactly as they are. Do not add new top-level main-menu buttons.

## Grouped feature centers

### 1. 🛡️ مركز الحماية والأمان
One grouped entry inside **الإدارة والحماية**:
- مركز العمليات الذكي
- الدفاع التكيفي
- كشف الحسابات الوهمية وتقييم الاشتباه
- التراجع عن الإجراءات القابلة للعكس
- الأرشيف الجنائي للأحداث والأدلة

### 2. ⭐ نظام السمعة والتقييم
One grouped entry inside **إدارة الأعضاء**:
- نقاط الأعضاء
- مستويات السمعة
- المكافآت والترقيات
- ترتيب الأعضاء

### 3. 📊 مركز الإحصائيات والتقارير
One grouped entry inside **الإحصائيات**:
- لوحة مراقبة المجموعة
- التقارير اليومية الذكية
- ملخص النشاط والمخالفات والأحداث

### 4. 🧠 الذكاء الاصطناعي
Keep this as its own existing main-menu section. Its planned feature entries are:
- المحقق الذكي
- العقل الجماعي
  - الذاكرة المترابطة
  - فهم تاريخ المجموعة
  - الربط بين الأحداث
- التنبؤ بالمشاكل
- المدير التنفيذي الذكي
- تحليل شخصيات الأعضاء
- ملخص المحادثات (the existing private recap feature remains available)

### 5. 🎮 مركز التفاعل والفعاليات
One grouped entry inside **التفاعل والترحيب**:
- التحديات والمسابقات
- الألعاب والفعاليات
- المكافآت وترتيب الفائزين

### 6. 📢 مركز الإعلانات
One grouped entry inside **التفاعل والترحيب**:
- إنشاء الإعلانات
- جدولة النشر
- تكرار الإعلانات
- تعديل الإعلانات وإيقافها

## Data and safety invariants

- Every group's settings, reputation, events, and memory must remain isolated by `chat_id`.
- Do not mix group memories or member statistics between groups.
- Preserve existing commands, handlers, role hierarchy, permissions, protection rules, backup/restore, music search, and Railway variables.
- No new feature may bypass owner/admin authorization.
- AI analysis must not issue automatic punishments based only on uncertain inferences.
- Rollback applies only to reversible actions; deleted Telegram messages cannot be guaranteed recoverable.
- Existing scheduled-message commands and private conversation recap remain available.

## Implementation status

- Navigation/grouping scaffold: added on branch `feature/nexus-feature-centers`.
- Feature engines for the new roadmap items: not yet implemented.
- Main branch and live Railway deployment: not changed by this roadmap commit.
