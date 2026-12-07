# حوار — 0.3.0 UI Alpha | دليل البناء وربط قاعدة البيانات

هذا إصدار موحد **لمعاينة الواجهات** وليس إصداراً تجارياً. لا يحتوي الأرشيف على APK مبني. لا تستخدم بيانات شخصية أو محادثات حساسة. لا تفتح واجهات الاختبار على الإنترنت.

## 1. التحديث والبناء (Windows PowerShell)
من مستودع المشروع الحالي، احفظ عملك قبل الاستبدال، ثم فك حزمة update في الجذر نفسه. راجع `git diff` و`git status`؛ لا ترفع ملفات `.env` أو مفاتيح أو قواعد بيانات أو شهادات خاصة.

```powershell
git status
git add android tests/kotlin/Phase11Checks.kt tests/test_ui_consolidation.py .github/workflows/ratchet-lab.yml README.md TEST-OLM-AR.md START-HERE-AR.md docs/UI_ALPHA_REPORT.md ui-core-results.txt ui-static-results.txt
git diff --cached --stat
git commit -m "HIWAR 0.3.0 - Consolidated Android UI alpha"
git push origin main
```

شغّل Actions → **HIWAR verified debug build** → Run workflow على `main`. اترك `olm_local_test` غير مفعّل لمعاينة الواجهات المحلية. بعد نجاح كل البوابات، حمّل `HIWAR-0.3.0-ui-alpha-emulator-tested-debug` من Artifacts وثبّت `HIWAR-debug.apk` على جهاز اختبار. عند فشل البناء أرسل سجل الخطأ. لا تتجاوز البوابات أو تستخدم APK غير مختبر. للتجربة الشبكية الخاصة، شغّل المسار نفسه مجدداً مع تفعيل `olm_local_test`؛ لا تستخدم نسخة المعاينة العادية لتلك التجربة.

## 2. ماذا يعمل؟
- شاشة القفل والخزنة والحساب التجريبي كما كانت؛ شريط تنقل جديد للمحادثات وجهات الاتصال والمكالمات والمساحات.
- البحث المحلي، تصفية المحادثات، كتابة وتعديل وحذف رسائل المستخدم المحلية. انقر على فقاعة رسالتك للوصول إلى خياراتها. الحذف محلي منطقي وليس مسحاً جنائياً مضموناً.
- معاينات إنشاء مجموعة وقناة ومكالمات الصوت والفيديو والمرفقات. لا تنشئ المجموعة أو القناة ولا تستخدم الكاميرا أو الميكروفون أو الملفات أو الشبكة. أدوات تلك الميزات معطلة صراحة.
- الحسابات والأجهزة ومختبر Olm السابق متاحان عبر الحساب في وضع الاختبار الخاص فقط، حسب إعداد البناء والخادم. لا تستخدم نموذج المعاينة المحلية باعتباره المحادثة الشبكية.

## 3. ربط قاعدة البيانات — عبر الخادم فقط
البنية الصحيحة: Android ← HTTPS API ← Rust/Axum ← PostgreSQL. لا تضع DATABASE_URL أو اسم مستخدم PostgreSQL أو كلمة مروره في APK. SQLCipher قاعدة محلية منفصلة ولا تستبدل PostgreSQL.

أولاً شغّل **HIWAR Rust backend integration** ثم **HIWAR private server integration** في GitHub Actions. لا تبدأ الاستضافة إذا فشل أي منهما. لا تتوقع أن بناء APK يكفي لاختبار PostgreSQL.

بعد نجاحهما، على Linux/WSL مع Docker Engine حديث وCompose v2 وPython 3 وOpenSSL (راجع PRIVATE-SERVER-AR.md للمتطلبات)، استخدم نسخة جديدة من المشروع داخل نظام ملفات Linux، ومن جذر المستودع:

```bash
cd infrastructure/private-test
python3 setup.py
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
umask 077
docker compose exec -T edge cat /data/caddy/pki/authorities/local/root.crt > "$HOME/hiwar-private-ca.crt"
curl --noproxy '*' --cacert "$HOME/hiwar-private-ca.crt" --tlsv1.3 --fail https://localhost:8443/health
```

ينشئ Compose PostgreSQL 16 ويطبق ملفات SQL عند إنشاء مجلد البيانات أول مرة، ويولد setup أسراراً مستقلة. لا تعِد التهيئة فوق قاعدة حقيقية. إذا تعذر الوصول للشهادة، راجع حالة Caddy أولاً. لا تستخدم curl -k. لا تفتح 5432 أو 8080 أو 8443 للعامة. لا تنقل أسرار Compose إلى GitHub أو التطبيق.

اتبع [PRIVATE-SERVER-AR.md](PRIVATE-SERVER-AR.md) لإعداد النفق الخاص أو ربط جهاز الاختبار بـADB، و[TEST-OLM-AR.md](TEST-OLM-AR.md) لإنشاء حسابين اصطناعيين والتحقق من البصمات وإرسال واستقبال الرسالة. في هذه النسخة يلزم APK مبني بخيار `olm_local_test` وبيئة اختبار مخصصة وشهادة CA محلية. تحقق من البصمات مباشرة، وأزل شهادة الاختبار وأوقف توجيه ADB بعد الاختبار. لا تتجاوز سياسة الجهاز أو تحقق TLS. لا ترفع PIN أو سجلات قاعدة البيانات أو مفاتيح أو رموز وصول.

## 4. قبل أي اتصال مستقل عبر الإنترنت أو إطلاق عام
يلزم: نجاح التجميع والتشغيل على Android/Rust/PostgreSQL؛ اختبار هاتفين فعلياً؛ إكمال المحادثات الشبكية متعددة الجهات؛ اعتماد بروتوكول التشفير ومراجعة Olm V2 التجريبي ومخاطر فقدان أو استرجاع الحالة؛ تنفيذ نقل الوسائط المشفرة، المجموعات والقنوات، المكالمات المشفرة؛ ربط نطاق HTTPS موثوق مع وضع اختبار مغلق ومصادقة مناسبة؛ إدارة الاستعادة وتدوير الأسرار، تحسين التزامن والحد من إساءة الاستخدام، وتدقيق أمني مستقل. لا يكفي توصيل قاعدة البيانات لتفعيل هذه الوظائف. لا توجد مقاومة مثبتة للكم أو ضمان بعدم الاختراق. الإشعارات الخارجية ممنوعة، ما يحد من استقبال المكالمات والرسائل عند إغلاق التطبيق.
