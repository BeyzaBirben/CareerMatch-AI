# Yapılandırma

Ortam ayarları için kökteki `.env.example` dosyasını `.env` olarak kopyalayın.
`.env` Git dışında tutulur. Uygulama API anahtarı olmadan açılır.

`job_boards.example.json` ileride eklenecek şirket panolarının boş şablonudur.
Doğrulanmış pano tokenları henüz eklenmemiştir; bu dosya canlı ilan erişimi sağlamaz.

`CAREERMATCH_UPLOAD_LIMIT_MB` uygulamanın planlanan CV sınırıdır. Streamlit'in
istek sınırı `.streamlit/config.toml` içinde ayrıca tanımlıdır. CV yükleme
özelliği eklendiğinde iki sınır birlikte ele alınacaktır.
