# حوار HIWAR — 0.3.2 | تشغيل تجريبي على Northflank

هذا الدليل لتجربة هاتفين باستخدام بيانات ورسائل غير حساسة. ليس إصداراً إنتاجياً ولا تصريحاً بأن التشفير اجتاز التدقيق. لا تشترِ أي خدمة أو نطاق. لا تحتاج إلى Linux أو WSL أو Tailscale على هاتفك في هذا الوضع. تحتاج حساب GitHub وحساب Northflank بخطة Sandbox المجانية. Northflank يشترط وسيلة دفع صالحة للتحقق؛ لا ترقِّ الحساب إلى خطة مدفوعة. تأكد أن كل مورد يظهر مجانياً قبل إنشائه؛ إن لم يظهر خيار مجاني، توقف.

## 1 — رفع التحديث على GitHub

خذ نسخة احتياطية من مشروعك. فك ضغط حزمة Update داخل جذر مستودع HIWAR (المجلد الذي يحتوي android وbackend و.git). في PowerShell:

```powershell
git status
git add .github android backend/rust_server infrastructure/northflank scripts tests README.md NORTHFLANK-AR.md docs/NORTHFLANK_REPORT.md northflank-validation.txt
git diff --cached --stat
git commit -m "HIWAR 0.3.2 - Northflank sandbox pilot"
git push origin main
```

قبل النشر، شغّل Actions → HIWAR Northflank pilot verification → Run workflow على main. انتظر نتيجة خضراء؛ إذا فشل لا تعرض الخدمة للإنترنت، وأرسل سجل الخطأ بعد حذف أي أسرار. راجع كذلك مسارات بناء APK وRust السابقة. إذا نفدت حصة GitHub Actions المجانية لا تفعل فوترة إضافية.

## 2 — إعداد الحساب وقاعدة البيانات

1. افتح https://app.northflank.com/ وسجّل الدخول. اختر Sandbox Free على Northflank Cloud (لا BYOC). لا تضف أي موارد مدفوعة.
2. أنشئ Project باسم `hiwar`، واختر منطقة متاحة في الخطة المجانية. اربط GitHub بالمستودع فقط (يفضّل private).
3. Create new → Addon → PostgreSQL. الاسم `hiwar-db`، الإصدار 16 إن توفر، نسخة واحدة، أصغر حصة مجانية؛ اختر TLS enabled و**لا** تجعل قاعدة البيانات publicly accessible. لا تضف تخزيناً أو نسخاً احتياطية مدفوعة. قاعدة البيانات جديدة ومخصصة للاختبار.
4. بعد التشغيل، افتح Connection details. استخدم `POSTGRES_URI` الداخلي لحساب قاعدة البيانات العادي، وليس `POSTGRES_URI_ADMIN`. سيحتاج الحساب العادي إلى ملكية قاعدة الاختبار أو صلاحية إنشاء جداول في public. إن لم تكن الصلاحيات متاحة توقف؛ لا تستخدم حساب المدير بدلاً منه. لا ترسل الرابط في محادثة ولا تضعه في GitHub.

## 3 — إنشاء رمز الدعوة

من جذر المشروع في PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\infrastructure\northflank\new-invitation.ps1
```

يظهر رقمان سداسيان بطول 64 خانة: الأول هو رمز الدعوة الذي تدخله على الهاتفين؛ الثاني SHA-256 للرمز، وهو الذي تضعه في إعدادات الخادم. لا ترفع أيّاً منهما إلى GitHub. احتفظ بالأول في مدير كلمات مرور وشاركه مع أخيك عبر قناة موثوقة؛ تغيير قيمة التجزئة وإعادة تشغيل الخادم يوقف الرمز القديم (ولا يلغي تلقائياً جلسات الحساب الموجودة). هذا الرمز مشترك للاختبار فقط وليس بديلاً عن كلمات المرور أو بصمات التشفير.

## 4 — خدمة الخادم

في المشروع نفسه، Create new → Service → Combined service (build and deploy). اختر مستودع GitHub وفرع main بعد نجاح اختبارات الخطوة 1. إعداد البناء Dockerfile:

| الحقل | القيمة |
|---|---|
| Build context | `/backend/rust_server` |
| Dockerfile location (relative to repository root) | `/backend/rust_server/Dockerfile` |
| Service name | `hiwar-api` |
| Instances | 1 |
| Compute | Sandbox المجاني فقط |
| Port | 8080, HTTP |
| Readiness HTTP | `/ready`, 8080 |
| Liveness HTTP | `/health`, 8080 |

اجعل المنفذ خاصاً أولاً. لا تشغّل خدمة Docker Compose على Northflank؛ يستخدم Dockerfile الموجود لبناء Rust، وقاعدة البيانات Addon منفصلة. في Environment variables / runtime secrets أضف:

| المفتاح | القيمة |
|---|---|
| `HIWAR_MODE` | `northflank-pilot` |
| `HIWAR_BIND` | `0.0.0.0:8080` |
| `DATABASE_URL` | قيمة POSTGRES_URI الداخلية العادية، سر runtime فقط (يمكن ربط Addon Secret Group مع alias لهذا الاسم) |
| `HIWAR_PILOT_KEY_SHA256` | القيمة الثانية من الخطوة 3، سر runtime فقط |

لا تضف `HIWAR_LOCAL_BACKEND`. لا تضع القيم كـbuild arguments. مسار Dockerfile ومسار Build context كلاهما بالنسبة إلى جذر المستودع. افحص سجل البناء وتأكد من أن الخدمة Ready. التطبيق ينفذ migrations تلقائياً في قاعدة اختبار جديدة، ويفرض VerifyFull لشهادة PostgreSQL مع مخزن شهادات Debian. إذا فشل TLS أو رفض صلاحيات الدور لا تخفض التحقق أو تستخدم admin؛ أرسل رسالة الخطأ غير الحساسة. قد تختلف أسماء الحقول قليلاً في لوحة التحكم. لا تفتح المنفذ قبل نجاح CI.

بعد نجاح الفحوصات وجاهزية الخدمة، اجعل HTTP port 8080 عاماً للحصول على عنوان Northflank HTTPS مجاني ينتهي بـ`.code.run`. رغم أن نقطة الدخول عامة، فإن خدمات الحساب والرسائل ترفض أي طلب بلا رمز الدعوة؛ فحص الصحة والجاهزية لا يعرضان بيانات الحسابات. هذه ليست شبكة خاصة أو حماية من كل أنواع حجب الخدمة. لا تستخدمها للإنتاج. لا تضف دومين أو Caddy أو Tailscale أو خدمة أخرى.

## 5 — فحص الرابط وبناء APK

استبدل المثال بالعنوان الفعلي الذي يظهر في Northflank؛ لا تستخدم عنوان المثال.

```powershell
$origin = 'https://YOUR-ACTUAL-HOST.code.run'
curl.exe --fail --silent "$origin/health"
curl.exe --fail --silent "$origin/ready"
curl.exe -i "$origin/v1/auth/me"
```

المتوقع: health وready = HTTP 200، وmode = `rust-northflank-pilot`؛ طلب auth بلا رمز = HTTP 403. حقل messaging_enabled يبقى false كإشارة أن الخادم ليس معتمداً للإنتاج. أي نتيجة أخرى: توقف ولا تستخدم بيانات شخصية. إذا كان الرابط لا يطابق النطاق الذي يظهر في لوحة التحكم، لا تدخل رمز الدعوة فيه.

GitHub Actions → HIWAR verified debug build → Run workflow:

* `olm_local_test`: غير محدد.
* `internet_pilot_origin`: عنوان HTTPS الكامل كما هو، من دون `/` في النهاية أو منفذ أو مسار.

بعد نجاح المسار كاملاً، حمّل artifact `HIWAR-0.3.2-internet-pilot-debug` واستخرج `HIWAR-debug.apk`. هذا APK تجريبي وليس إصدار المتجر. ثبّت الملف نفسه على الهاتفين. قد تختلف توقيعات debug بين عمليات بناء GitHub؛ لا تحذف التطبيق إذا تعذر التحديث قبل حفظ أي معلومات مهمة. استخدم تثبيتاً تجريبياً نظيفاً عند الحاجة، مع حسابات جديدة، ولا تحذف خزنة تحوي بيانات حقيقية.

## 6 — تجربة الهاتفين

1. افتح التطبيق على الهاتفين وأنشئ رقم PIN محلياً. ادخل إلى الحساب والهوية.
2. أدخل رمز الدعوة الأول على الهاتفين، وأنشئ حسابين باسمين مختلفين، وكلمة مرور اختبار مستقلة لكل حساب بطول 15 حرفاً فأكثر. لا تستخدم كلمات مرورك الأخرى.
3. في كل هاتف: هوية الأجهزة → تسجيل الجهاز الأول. ثم المحادثات الشبكية التجريبية → نشر الهوية ومفتاح المحادثة.
4. ابحث عن اسم المستخدم الآخر. قارنا بصمتي المحادثة عبر قناة مستقلة قبل تثبيت جهة الاتصال. لا تثق بنتيجة الدليل تلقائياً.
5. أرسل رسالة اختبار غير حساسة، واضغط مزامنة على هاتف المستلم، ثم أرسل رداً. كرر على شبكتين مختلفتين، وبعد إغلاق التطبيق وإعادة فتحه، وبعد انقطاع الإنترنت. لا توجد إشعارات خارجية؛ المزامنة يدوية. هذه النسخة تدعم جهة اتصال واحدة وجهازاً واحداً في المسار التجريبي.
6. إذا نجح الاختبار، احتفظ بنتيجة الاختبار فقط؛ لا تشارك مفاتيح أو رموز أو بيانات الدخول. إذا فشل أرسل اسم خطوة الفشل ورسالة الخطأ العامة. لا تستخدم المحادثات الحساسة قبل مراجعة أمنية مستقلة.

## مراجع

- https://northflank.com/pricing
- https://northflank.com/docs/v1/application/build/build-with-a-dockerfile
- https://northflank.com/docs/v1/application/databases-and-persistence/deploy-databases-on-northflank/deploy-postgresql-on-northflank
- https://northflank.com/docs/v1/application/databases-and-persistence/access-a-database
- https://northflank.com/docs/v1/application/network/configure-ports
