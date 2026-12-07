# حوار — اختبار نقل الخادم إلى Rust وPostgreSQL (2.1.7)

هذه نسخة مصدرية للاختبار وليست خادماً إنتاجياً. لا تغيّر تطبيق Android أو إعداد الاستضافة العامة. لا تستخدم بيانات حقيقية أو قاعدة بيانات قائمة.

1. فك حزمة Update داخل جذر المشروع الموجود لديك.
2. راجع `git status` ثم أضف ملفات التحديث المعروفة فقط، ولا ترفع الأسرار أو `.env` أو قواعد البيانات.
3. نفذ `git push origin main` بعد Commit.
4. من GitHub → Actions → **HIWAR Rust backend integration** → Run workflow على `main`.
5. راجع خطوات Compile and test Rust وCross-backend contract verification. أرسل أول سجل خطأ كاملاً إن ظهر. لا تعِد تشغيل Commit قديم.

إذا توفر Rust وPostgreSQL محلياً (Linux) فأنشئ قاعدة اختبار فارغة بحساب مستقل، واضبط `DATABASE_URL` في البيئة محلياً دون إيداعه في Git. ثم من جذر المستودع:

```bash
cargo test --manifest-path backend/rust_server/Cargo.toml
cargo build --manifest-path backend/rust_server/Cargo.toml
python -m pip install -r backend/identity_api/requirements.txt
python scripts/test_rust_backend_contract.py --rust backend/rust_server/target/debug/hiwar-foundation
```

يشغل الاختبار الخدمة ويعيد تشغيلها ويغلقها؛ يجب أن يكون المنفذ 18717 متاحاً. لا تشغله على بيانات مستخدمين حقيقيين. يمكن إضافة `--native` مع مسار برنامج Olm المضيف المبني كما في GitHub. الاختبار عبر HTTP محلي فقط؛ لا توصل الهاتف بهذا العنوان ولا تفتح المنفذ خارج الكمبيوتر. يبقى مسار الاختبار القديم HTTPS على Python كما هو.

لا يوجد APK جديد أو نشر عبر الإنترنت ضمن هذا التحديث. نجاح GitHub شرط للانتقال إلى اختبار الاستضافة الخاصة. راجع `docs/PHASE_2_1_7_REPORT.md` للحدود.
