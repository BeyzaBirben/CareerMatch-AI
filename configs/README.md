# Yapılandırma

Ortam ayarları için kökteki `.env.example` dosyasını `.env` olarak kopyalayın.
`.env` Git dışında tutulur. Uygulama API anahtarı olmadan açılır.

`job_boards.json` incelenen şirket panolarını, `job_boards.example.json` yapılandırma biçimini gösterir. Canlı erişim için doğrulanmış kimlik, etkin pano ve hem alım hem yerel işleme için belgeli onay gerekir.

`CAREERMATCH_UPLOAD_LIMIT_MB` uygulamanın planlanan CV sınırıdır. Streamlit'in
istek sınırı `.streamlit/config.toml` içinde ayrıca tanımlıdır. CV yükleme
özelliği eklendiğinde iki sınır birlikte ele alınacaktır.
