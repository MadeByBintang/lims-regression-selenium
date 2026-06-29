from locust import HttpUser, task, between

class LimsLoadTest(HttpUser):
    # Waktu tunggu jeda antar request simulasi user (1 sampai 3 detik)
    wait_time = between(1, 3)

    def on_start(self):
        """
        Dijalankan pertama kali ketika virtual user (VU) spawn.
        VU harus login terlebih dahulu agar mendapatkan session cookies
        dan token CSRF untuk request POST.
        """
        # 1. Ambil halaman login untuk mengambil CSRF Token
        response = self.client.get("/login")
        
        # Ekstrak CSRF token dari meta tag atau hidden input (contoh sederhana via teks)
        # Di Laravel, session/cookies otomatis disimpan oleh self.client (yang merupakan requests.Session)
        
        csrf_token = ""
        if 'name="_token" value="' in response.text:
            csrf_token = response.text.split('name="_token" value="')[1].split('"')[0]
        
        # 2. Lakukan Login
        self.client.post("/login", data={
            "_token": csrf_token,
            "email": "laboran@lims.id",
            "password": "password"
        })

    @task(3)
    def view_dashboard_queue(self):
        """
        Mensimulasikan user yang membuka halaman dashboard antrean.
        Prioritas (weight) = 3 (lebih sering dilakukan).
        """
        self.client.get("/thermal/queue")

    @task(1)
    def search_patient(self):
        """
        Mensimulasikan user mencari sampel pasien di kolom pencarian.
        Prioritas = 1.
        """
        self.client.get("/thermal/queue?search=Budi")
        
    @task(2)
    def view_create_form(self):
        """
        Mensimulasikan user membuka form pengisian suhu.
        Prioritas = 2.
        """
        self.client.get("/thermal/create")
