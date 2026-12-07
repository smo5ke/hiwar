# حوار HIWAR 0.3.3 — دليل Render + Aiven

نسخة اختبار لشخصين على Android ببيانات غير حساسة. لا تستخدمها للإنتاج أو لبيانات سرية. الخادم على Render العام مع رمز دعوة، وقاعدة PostgreSQL على Aiven عبر TLS VerifyFull. لا تحتاج إلى VPS أو دومين أو Tailscale أو Linux/WSL على حاسوبك. لا تشترِ أي خدمة. خطة Render Free تدخل السكون بعد 15 دقيقة من الخمول، وقد تستغرق الاستجابة الأولى نحو دقيقة؛ Aiven Free يوفر 1 GB تخزين و20 اتصالاً كحد أقصى وقد يوقف قاعدة خاملة. لا توجد ضمانات توافر، ولا تفعل فوترة إضافية إذا تجاوزت الحصص. راجع السعر الظاهر قبل إنشاء كل مورد.

## 1. رفع المشروع واختبار الخادم قبل النشر

إذا كنت على 0.3.2 Northflank، فك ضغط حزمة Update داخل جذر مستودعك (حيث يوجد android وbackend و.git)، مع حفظ التعديلات المحلية أولاً. إذا تجاوزت عدة مراحل استخدم Full Project وانسخ محتويات مجلد HIWAR إلى المستودع دون حذف .git أو الخزائن المحلية. في PowerShell:

```powershell
git status
git add .github android backend/rust_server infrastructure/render-aiven scripts tests render.yaml .gitignore README.md RENDER-AIVEN-AR.md docs/RENDER_AIVEN_REPORT.md render-aiven-validation.txt
git diff --cached --stat
git commit -m "HIWAR 0.3.3 - Render Aiven pilot"
git push origin main
```

لا ترفع أي أسرار أو شهادات خاصة أو ملفات محلية. من GitHub → Actions → **HIWAR Render Aiven verification** → Run workflow → main. هذا المسار يختبر Rust وPostgreSQL مع شهادة اختبار موثوقة، ورفض شهادة أو مضيف غير صحيحين، وOlm ومجموعة العقود، ويبني صورة Docker ويختبر هوية مستخدم التشغيل. لا تستخدم قاعدة بيانات حقيقية مع اختبارات CI. إن فشل توقف قبل النشر؛ أرسل اسم الخطوة وسجل الخطأ بعد تنقيحه. لا تتجاوز الحصة المجانية في GitHub.

## 2. إنشاء PostgreSQL المجانية على Aiven

افتح https://console.aiven.io/ وسجل الدخول. أنشئ مشروعاً باسم hiwar، ثم Create service → PostgreSQL → Free (لا خطة Trial أو مدفوعة). الاسم hiwar-db. اختر أقرب منطقة مجانية متاحة إلى Frankfurt إن أمكن. انتظر Running. في Databases أنشئ قاعدة جديدة باسم `hiwar`. في Users أنشئ مستخدماً باسم `hiwar_app`، بكلمة مرور مولدة من Aiven. لا تستعمل `avnadmin` في Render. احتفظ بمعلومات المضيف والمنفذ وكلمة مرور المستخدم وملف CA certificate بشكل خاص.

لمنح صلاحيات إنشاء جداول التطبيق في القاعدة الجديدة، استخدم pgAdmin المجاني على Windows (https://www.pgadmin.org/download/pgadmin-4-windows/). سجّل اتصالاً جديداً بإعدادات Aiven: host والمنفذ من Overview، Maintenance database = hiwar، username = avnadmin، password = كلمة مرور المدير، SSL mode = Verify-Full، Root certificate = ملف CA الذي نزلته من Aiven. افتح Query Tool على **hiwar** فقط وليس قاعدة قديمة. نفذ:

```sql
GRANT CONNECT ON DATABASE hiwar TO hiwar_app;
GRANT USAGE, CREATE ON SCHEMA public TO hiwar_app;
```

إذا رفض Aiven منح صلاحية schema لأن public يملكه postgres، اتبع طريقة Aiven الرسمية في قاعدة hiwar الجديدة فقط (https://aiven.io/docs/products/postgresql/howto/claim-public-schema-ownership):

```sql
CREATE EXTENSION IF NOT EXISTS aiven_extras CASCADE;
SELECT * FROM aiven_extras.claim_public_schema_ownership();
GRANT USAGE, CREATE ON SCHEMA public TO hiwar_app;
```

إن فشلت أي خطوة، توقف ولا تستخدم حساب المدير للتطبيق. تحقق من الصلاحيات:

```sql
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolreplication, rolbypassrls
FROM pg_roles WHERE rolname = 'hiwar_app';
SELECT has_schema_privilege('hiwar_app','public','USAGE'),
       has_schema_privilege('hiwar_app','public','CREATE');
```

المتوقع: كل أعلام الدور false والصلاحيتان true. جرّب الاتصال عبر pgAdmin بالمستخدم hiwar_app وبنفس CA، ثم أغلق الاتصال. انسخ Service URI لهذا المستخدم وللقاعدة hiwar من Aiven (صيغة postgres:// أو postgresql://). لا تستخدم URL يحتوي على مستخدم المدير أو عنوان IP بدلاً من اسم المضيف. إذا عدلت اسم القاعدة فعدّل الجزء الأخير من الرابط فقط. إذا لم يعرض Aiven URI للمستخدم، أنشئه محلياً مع ترميز كلمة المرور URI percent-encoding؛ لا ترسلها لنا. يُفرض VerifyFull داخل الكود حتى لو كان الرابط يحتوي sslmode=require. لا تلغِ TLS عند تعثر الاتصال.

## 3. توليد رمز الدخول التجريبي

من جذر المشروع، نفذ:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\infrastructure\render-aiven\new-invitation.ps1
```

يظهر رمزان بطول 64 خانة. الأول تدخله أنت وأخوك في تطبيق حوار، والثاني بصمة SHA-256 للأول تضعها في Render. احفظهما محلياً ولا تنشرهما. الرمز مشترك للاختبار، لا يحل محل تسجيل الدخول والتحقق من بصمات أجهزة الطرفين.

## 4. إنشاء خدمة Render بعد نجاح CI

افتح https://dashboard.render.com/ → New → Web Service → اختر GitHub والمستودع وفرع main. اختر الإعدادات التالية قبل Deploy:

| الحقل | القيمة |
|---|---|
| Name | hiwar-api (أو اسم متاح) |
| Language/Runtime | Docker |
| Branch | main |
| Region | Frankfurt أو منطقة مجانية متاحة |
| Instance type | Free |
| Root Directory | backend/rust_server |
| Dockerfile Path | ./Dockerfile.render (نسبياً إلى Root Directory) |
| Docker Build Context Directory | . |
| Health Check Path | /ready |
| Auto-Deploy | Off |

إن لم يظهر Root Directory اتركه فارغاً، وحدد Dockerfile Path = ./backend/rust_server/Dockerfile.render وDocker Build Context = ./backend/rust_server. لا تستخدم Docker Compose ولا قاعدة Render المؤقتة. لا تضف قرصاً أو خدمة مدفوعة. يوجد render.yaml كبديل Blueprint اختياري، لكن الإعداد اليدوي أعلاه أسهل لتجهيز الأسرار قبل النشر.

أضف Environment Variables غير السرية:

| Key | Value |
|---|---|
| HIWAR_MODE | render-pilot |
| HIWAR_BIND | 0.0.0.0:8080 |
| PORT | 8080 |

ضمن Advanced → Secret Files أو Environment → Secret Files أضف ثلاثة ملفات بالاسم الحرفي:

| Filename | Contents |
|---|---|
| hiwar-db-url | رابط PostgreSQL الخاص بـ hiwar_app و hiwar، سطر واحد فقط |
| aiven-ca.pem | كامل محتوى CA certificate الذي نزّلته من Aiven، بما في ذلك BEGIN/END CERTIFICATE |
| hiwar-pilot-digest | الرمز الثاني (بصمة SHA-256)، 64 خانة |

لا تضع الأسرار في Environment Variables أو Build Args أو GitHub. Dockerfile.render يقرأ ملفات /etc/secrets وقت التشغيل، ولا ينسخها إلى الصورة. إذا كان Aiven يوفر IP allowlist فقيّدها بنطاقات Outbound IP Addresses لخدمة Render حسب لوحة Render، وأضف عنوانك مؤقتاً للإدارة عند الحاجة فقط. قد تكون قاعدة Aiven قابلة للوصول عبر الإنترنت بخلاف الشبكة الخاصة؛ TLS وكلمة المرور والصلاحيات المحدودة ضرورية. لا تفتح الوصول إلى حساب المدير على الهاتف. إذا لم يتوفر ضبط IP في الخطة المجانية، اعتبرها قيداً للاختبار فقط.

اضغط Deploy Web Service بعد التحقق من Free ومن عدم ظهور رسوم. عند التشغيل ينشئ Rust الجداول تلقائياً بحساب hiwar_app؛ لا تنفذ migrations يدوياً. قد يستغرق البناء الأول وقتاً بسبب Rust. عند الفشل راجع Logs ثم أرسل الرسالة العامة فقط؛ لا تستخدم --insecure ولا تلغ التحقق من الشهادة ولا تنشر الأسرار. إذا ظهرت مشكلة صلاحيات لا تمنح hiwar_app صلاحية مدير أو superuser. لا يوجد وصول SSH/Shell مجاني مضمون في Render.

## 5. فحص HTTPS وبناء APK

انسخ عنوان Render الحقيقي (ينتهي onrender.com)، واستبدل المثال التالي به بدون شرطة مائلة في النهاية:

```powershell
$origin = 'https://YOUR-ACTUAL-SERVICE.onrender.com'
curl.exe --max-time 90 -i "$origin/health"
curl.exe --max-time 90 -i "$origin/ready"
curl.exe --max-time 90 -i "$origin/v1/auth/me"
```

المتوقع 200 على health وready، mode = rust-render-pilot، و403 على auth/me من دون رمز. حقل messaging_enabled = false علامة عدم اعتماد الإنتاج، وليس اختباراً لتسليم الرسائل. لا تضع الرمز في أمر curl أو سجل الأوامر. إذا أعاد Render صفحة بدء التشغيل أو خطأ 503، أعد فحص الجاهزية يدوياً؛ لا تكرر طلبات تسجيل الحساب أو الرسائل تلقائياً.

في GitHub Actions → **HIWAR verified debug build** → Run workflow:
- olm_local_test: غير محدد.
- internet_pilot_origin: العنوان الحقيقي https://...onrender.com بدون / أو منفذ أو مسار. لا تضع رابط قاعدة البيانات أو أي رمز.

بعد نجاح المسار كاملاً حمّل artifact `HIWAR-0.3.3-internet-pilot-debug` واستخرج `HIWAR-debug.apk` (ليس ملف AndroidTest). ثبت نفس الملف على الهاتفين. إذا اختلف توقيع نسخة debug، لا تحذف خزنة أو بيانات مهمة؛ استخدم جهاز اختبار أو تثبيتاً نظيفاً فقط بعد التأكد من عدم وجود بيانات مهمة. لا يوجد APK مرفق بالحزمة ولا اعتماد نشر في المتجر.

## 6. تجربة التواصل

1. افتح حوار على كل هاتف، جهز PIN محلياً، ثم الحساب والهوية. أدخل رمز الدعوة الأول.
2. أنشئ حسابين مختلفين باسم مستخدم أحرف إنجليزية صغيرة/أرقام/underscore، يبدأ بحرف، 3 إلى 32 خانة. استخدم كلمات مرور اختبارية مختلفة بطول 15–128 حرفاً.
3. في كل هاتف افتح هوية الأجهزة → تسجيل الجهاز الأول. ثم المحادثات الشبكية التجريبية → نشر الهوية ومفتاح المحادثة. تحقق من بصمتي الطرفين عبر قناة مستقلة قبل تثبيت جهة الاتصال.
4. ابحث عن المستخدم الآخر، أرسل رسالة اختبار واضغط مزامنة على الهاتف المستلم ثم أرسل الرد. كرر الاختبار على شبكتين مختلفتين وبعد إغلاق التطبيق وانقطاع الاتصال. لا توجد إشعارات خارجية؛ المزامنة يدوية. المسار يدعم جهة اتصال واحدة وجهازاً واحداً في النسخة التجريبية. لا توجد محركات وسائط أو مكالمات أو مجموعات إنتاجية.
5. اختبر بعد خمول Render؛ قد تظهر رسالة عدم جاهزية، أعد المحاولة يدوياً. الخادم لا يعيد طلبات التعديل تلقائياً. عند مشاركة النتيجة لا ترسل رموز الدعوة أو كلمات المرور أو المفاتيح.

## 7. المراجع والحدود

- https://render.com/docs/free
- https://render.com/docs/docker-secrets
- https://render.com/docs/monorepo-support
- https://render.com/docs/outbound-ip-addresses
- https://aiven.io/docs/products/postgresql/concepts/pg-free-tier
- https://aiven.io/docs/products/postgresql/howto/manage-service-users
- https://aiven.io/docs/products/postgresql/howto/claim-public-schema-ownership
- https://aiven.io/docs/products/postgresql/howto/connect-pgadmin

النسخة الحالية تهيئة سحابية تجريبية غير معتمدة. لم يتم إنشاء موارد على حسابك أو تشغيل Rust/PostgreSQL أو Android فعلياً في بيئة التطوير. لا تزال بوابات GitHub واختبار الهاتفين الفعلي مطلوبين؛ لا تستخدم بيانات حساسة. خطة مجانية لا تعني توافراً مضموناً أو منع كل أنواع إساءة الاستخدام. لا ترقِّ أي خدمة مدفوعة. إذا احتجت إيقاف التجربة، أوقف خدمة Render؛ لا تحذف قاعدة البيانات أو خزنة الهاتف دون حفظ ما تحتاج إليه.
