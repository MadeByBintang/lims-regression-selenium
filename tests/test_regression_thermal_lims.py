"""
LIMS RT-PCR — Selenium Regression Test Suite
Studi Kasus: Sistem Inaktivasi Termal Extraction-Free RT-PCR
"""

import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

BASE_URL      = "http://127.0.0.1:8000"
LOGIN_URL     = f"{BASE_URL}/login"
QUEUE_URL     = f"{BASE_URL}/thermal/queue"
CREATE_URL    = f"{BASE_URL}/thermal/create"

LABORAN_EMAIL = "laboran@lims.id"
LABORAN_PASS  = "password"
SUPERVISOR_EMAIL = "supervisor@lims.id"
SUPERVISOR_PASS  = "password"

WAIT_TIMEOUT  = 10

@pytest.fixture(scope="class")
def driver():
    options = Options()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1366,768")
    options.add_argument("--incognito")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    # Nonaktifkan popup "Save Password" dan deteksi kebocoran password (leaked password)
    prefs = {
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
        "safebrowsing.enabled": False
    }
    options.add_experimental_option("prefs", prefs)

    service = Service(ChromeDriverManager().install())
    _driver = webdriver.Chrome(service=service, options=options)
    _driver.implicitly_wait(WAIT_TIMEOUT)
    yield _driver
    _driver.quit()

@pytest.fixture(autouse=True)
def reset_session(driver):
    # Hapus semua cookies untuk memastikan session benar-benar ter-logout antar test
    driver.delete_all_cookies()
    yield

def login(driver, email: str, password: str) -> None:
    driver.get(LOGIN_URL)
    wait = WebDriverWait(driver, WAIT_TIMEOUT)
    wait.until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").clear()
    driver.find_element(By.NAME, "email").send_keys(email)
    driver.find_element(By.NAME, "password").clear()
    driver.find_element(By.NAME, "password").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    wait.until(EC.url_contains("/thermal/queue"))

def login_as_laboran(driver) -> None:
    login(driver, LABORAN_EMAIL, LABORAN_PASS)

def navigate_to_create(driver) -> None:
    driver.get(CREATE_URL)
    WebDriverWait(driver, WAIT_TIMEOUT).until(
        EC.presence_of_element_located((By.ID, "sample_id"))
    )

def select_first_sample(driver) -> None:
    select_element = Select(driver.find_element(By.ID, "sample_id"))
    if len(select_element.options) > 1:
        select_element.select_by_index(1)

def fill_thermal_form(driver, temperature: str, duration: str = "10") -> None:
    temp_input = driver.find_element(By.ID, "temperature_celsius")
    temp_input.clear()
    temp_input.send_keys(temperature)

    dur_input = driver.find_element(By.ID, "duration_minutes")
    dur_input.clear()
    dur_input.send_keys(duration)

def submit_form(driver) -> None:
    # Tangkap elemen lama untuk mendeteksi reload halaman
    old_form = driver.find_element(By.TAG_NAME, "form")
    driver.find_element(By.ID, "duration_minutes").submit()
    # Tunggu sampai halaman selesai me-reload (form lama hilang dari memori)
    WebDriverWait(driver, WAIT_TIMEOUT).until(EC.staleness_of(old_form))

def get_error_messages(driver) -> list[str]:
    try:
        errors = driver.find_elements(By.CSS_SELECTOR, ".text-red-600, [class*='text-red']")
        return [e.text.strip() for e in errors if e.text.strip()]
    except NoSuchElementException:
        return []

@pytest.mark.usefixtures("driver")
class TestThermalRegression:

    def test_tc_reg_01_suhu_bawah_batas_ditolak(self, driver):
        """TC-REG-01: Suhu < 95.0°C ditolak"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="94.9", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".text-red-600"))
        )
        errors = get_error_messages(driver)
        assert any("95" in e or "minimal" in e.lower() for e in errors)
        assert "timer" not in driver.current_url

    def test_tc_reg_02_suhu_atas_batas_ditolak(self, driver):
        """TC-REG-02: Suhu > 98.0°C ditolak"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="98.1", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".text-red-600"))
        )
        errors = get_error_messages(driver)
        assert any("98" in e or "RNA" in e for e in errors)
        assert "timer" not in driver.current_url

    def test_tc_reg_03_suhu_valid_berhasil_disimpan(self, driver):
        """TC-REG-03: Suhu valid (95-98) disimpan"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="96.0", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("/timer"))
        assert "timer" in driver.current_url
        assert "96" in driver.page_source or "°C" in driver.page_source

    def test_tc_reg_04_suhu_batas_bawah_95_diterima(self, driver):
        """TC-REG-04: Suhu 95.0°C diterima"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="95.0", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("/timer"))
        assert "timer" in driver.current_url

    def test_tc_reg_05_suhu_batas_atas_98_diterima(self, driver):
        """TC-REG-05: Suhu 98.0°C diterima"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="98.0", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("/timer"))
        assert "timer" in driver.current_url

    def test_tc_reg_06_durasi_bawah_minimum_ditolak(self, driver):
        """TC-REG-06: Durasi < 5 menit ditolak"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="96.0", duration="4")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".text-red-600, p[class*=red]"))
        )
        errors = get_error_messages(driver)
        assert any("5 menit" in e or "minimal" in e.lower() for e in errors)

    def test_tc_reg_07_durasi_atas_maksimum_ditolak(self, driver):
        """TC-REG-07: Durasi > 30 menit ditolak"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="96.0", duration="31")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".text-red-600, p[class*=red]"))
        )
        errors = get_error_messages(driver)
        assert any("30 menit" in e or "maksimal" in e.lower() for e in errors)

    def test_tc_reg_08_dashboard_queue_accessible_after_login(self, driver):
        """TC-REG-08: Dashboard queue dapat diakses"""
        login_as_laboran(driver)
        driver.get(QUEUE_URL)

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.presence_of_element_located((By.CSS_SELECTOR, "h1")))
        h1 = driver.find_element(By.CSS_SELECTOR, "h1")
        assert "Antrean" in h1.text or "Dasbor" in h1.text
        assert len(driver.find_elements(By.TAG_NAME, "table")) >= 1

    def test_tc_reg_09_search_patient_name_works(self, driver):
        """TC-REG-09: Fitur search berfungsi"""
        login_as_laboran(driver)
        driver.get(QUEUE_URL)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='search']"))
        )
        search_input = driver.find_element(By.CSS_SELECTOR, "input[name='search']")
        search_input.clear()
        search_input.send_keys("Budi")
        search_input.submit()

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("search=Budi"))
        assert "search=Budi" in driver.current_url
        assert "Budi" in driver.page_source or "Tidak ada sampel" in driver.page_source

    def test_tc_reg_10_unauthenticated_redirect_to_login(self, driver):
        """TC-REG-10: Akses tanpa login diredirect"""
        driver.delete_all_cookies()
        driver.get(QUEUE_URL)
        time.sleep(1)

        is_redirected_to_login = (
            "login" in driver.current_url or
            len(driver.find_elements(By.NAME, "email")) > 0
        )
        assert is_redirected_to_login

    def test_tc_reg_11_realtime_temperature_indicator(self, driver):
        """TC-REG-11: Indikator suhu realtime AlpineJS"""
        login_as_laboran(driver)
        navigate_to_create(driver)

        temp_input = driver.find_element(By.ID, "temperature_celsius")
        temp_input.clear()
        temp_input.send_keys("96.0")
        time.sleep(0.5)

        page_source = driver.page_source
        assert "optimal" in page_source.lower() or "95-98" in page_source or "✓" in page_source

        temp_input.clear()
        temp_input.send_keys("90.0")
        time.sleep(0.5)

        low_indicators = driver.find_elements(By.CSS_SELECTOR, "[x-show='isLow']")
        assert len(low_indicators) > 0
        assert any(ind.is_displayed() for ind in low_indicators)

    def test_tc_reg_12_mulai_proses_button_navigates_to_create(self, driver):
        """TC-REG-12: Navigasi tombol 'Mulai Proses'"""
        login_as_laboran(driver)
        driver.get(QUEUE_URL)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "table"))
        )
        mulai_buttons = driver.find_elements(
            By.XPATH, "//a[contains(text(), 'Mulai Proses') or contains(text(), '▶')]"
        )

        if not mulai_buttons:
            pytest.skip("Tidak ada sampel waiting_thermal di queue")

        mulai_buttons[0].click()
        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("/thermal/create"))

        assert "thermal/create" in driver.current_url
        selected_value = Select(driver.find_element(By.ID, "sample_id")).first_selected_option.get_attribute("value")
        assert selected_value != ""


@pytest.mark.usefixtures("driver")
class TestThermalEdgeCases:

    def test_suhu_non_numerik_ditolak(self, driver):
        """Edge Case: Input huruf disanitasi oleh AlpineJS"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)

        temp_input = driver.find_element(By.ID, "temperature_celsius")
        temp_input.send_keys("abc")
        time.sleep(0.3)

        assert "abc" not in temp_input.get_attribute("value")

    def test_sample_id_kosong_ditolak(self, driver):
        """Edge Case: Submit tanpa sample_id"""
        login_as_laboran(driver)
        navigate_to_create(driver)

        fill_thermal_form(driver, temperature="96.0", duration="10")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".text-red-600, [class*=red]"))
        )
        errors = get_error_messages(driver)
        assert any("sampel" in e.lower() or "wajib" in e.lower() for e in errors)

    def test_timer_page_loads_with_correct_info(self, driver):
        """Edge Case: Halaman timer memuat info dengan benar"""
        login_as_laboran(driver)
        navigate_to_create(driver)
        select_first_sample(driver)
        fill_thermal_form(driver, temperature="96.0", duration="5")
        submit_form(driver)

        WebDriverWait(driver, WAIT_TIMEOUT).until(EC.url_contains("/timer"))
        
        page_source = driver.page_source
        assert "Sedang Dipanaskan" in page_source or "Dipanaskan" in page_source
        assert "96" in page_source
        assert len(driver.find_elements(By.CSS_SELECTOR, "button[disabled]")) > 0

if __name__ == "__main__":
    import subprocess
    subprocess.run([
        "pytest",
        __file__,
        "-v",
        "--tb=short",
        f"--html=reports/regression_report.html",
        "--self-contained-html"
    ])
