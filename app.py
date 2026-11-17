import streamlit as st

from careermatch.config import Settings


def main() -> None:
    settings = Settings()
    st.set_page_config(page_title=settings.app_name, page_icon="🎯", layout="wide")
    st.title(settings.app_name)
    st.caption("CV ve iş ilanlarını açıklanabilir biçimde eşleştirme projesi")
    st.info("Proje kurulumu tamamlandı. Bu ekran başlangıç sayfasıdır.")
    st.subheader("Planlanan iş akışı")
    st.markdown(
        "1. Türkçe veya İngilizce PDF CV yükle.\n"
        "2. Çıkarılan becerileri gözden geçir ve düzenle.\n"
        "3. İş ilanlarını filtrele ve eşleşme gerekçelerini incele."
    )
    st.warning(
        "CV işleme, canlı ilan arama ve sıralama henüz uygulanmadı. "
        "Bu sayfa herhangi bir ilan veya eşleşme puanı üretmez."
    )
    st.caption(f"Planlanan CV yükleme sınırı: {settings.upload_limit_mb} MB")


if __name__ == "__main__":
    main()
