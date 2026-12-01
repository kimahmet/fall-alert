# fall-alert

WiFi sinyaliyle (CSI) düşme algılayan ve düşme olunca e-posta gönderen deneme projesi.
Raspberry Pi üzerinde [Nexmon CSI](https://github.com/seemoo-lab/nexmon_csi) ile çalışır. Kamera veya giyilebilir cihaz gerekmez.

> **Uyarı:** Bu bir deneme projesidir, tıbbi cihaz değildir. Yanlış alarm verebilir veya bir düşmeyi kaçırabilir. Hayati durumlar için tek güvence olarak kullanmayın. Yalnızca kendi evinizde ve izlenen kişinin onayıyla kullanın.

## Nasıl çalışır

1. Modem WiFi paketleri gönderir. Raspberry Pi bu paketlerin CSI verisini (alt taşıyıcı genlikleri) okur.
2. Odada biri hareket edince sinyal değişir. Program bunu bir **hareket seviyesine** çevirir.
3. **Ani büyük hareket** ve ardından **8 saniye hareketsizlik** görülürse düşme sayılır.
4. [FormSubmit](https://formsubmit.co) üzerinden e-posta gönderilir. Aynı olay için 5 dakikada en fazla bir mail gider.

## Gereksinimler

- Raspberry Pi 3B+ veya 4 (bcm43455c0 WiFi çipi)
- Nexmon CSI kurulu Raspberry Pi OS ([kurulum rehberi](https://github.com/seemoo-lab/nexmon_csi#getting-started))
- Python 3.8+ (ek paket gerekmez)

## Kurulum

```sh
git clone https://github.com/kimahmet/fall-alert.git
cd fall-alert
```

**1. Modemin kanalını ve MAC adresini öğren.** Modemin arayüzünden ya da başka bir cihazda `iw dev wlan0 link` ile bulabilirsin.

**2. CSI yakalamayı başlat:**

```sh
sudo ./setup_csi.sh 36/80 aa:bb:cc:dd:ee:ff
```

**3. Trafik üret.** CSI yalnızca modemin gönderdiği paketlerden okunur. Saniyede en az 20–50 paket gerekir. Ağdaki başka bir cihazdan Pi'ye sürekli ping at:

```sh
ping -i 0.02 <pi-ip-adresi>
```

**4. Kalibre et.** Önce oda boşken, sonra biri yürürken, sonra biri yere otururken çalıştır ve değerleri not et:

```sh
sudo python3 fall_alert.py --calibrate --mac aa:bb:cc:dd:ee:ff
```

- `--still`: boş oda veya hareketsiz kişi değerinin biraz üstü
- `--spike`: ani yere oturma/düşme anındaki tepe değerinin biraz altı

**5. Mail olmadan dene:**

```sh
sudo python3 fall_alert.py --dry-run --mac aa:bb:cc:dd:ee:ff --spike 0.5 --still 0.1
```

**6. Gerçek çalıştırma:**

```sh
sudo FALL_ALERT_EMAIL=sen@ornek.com python3 fall_alert.py --mac aa:bb:cc:dd:ee:ff --spike 0.5 --still 0.1
```

İlk mailde FormSubmit bir **aktivasyon linki** gönderir. Linke tıklamadan uyarı mailleri gelmez.

## Seçenekler

| Seçenek | Varsayılan | Açıklama |
|---|---|---|
| `--iface` | `wlan0` | CSI paketlerinin geldiği arayüz |
| `--mac` | yok | Sadece bu vericiden gelen paketleri kullan |
| `--email` | `$FALL_ALERT_EMAIL` | Uyarının gideceği adres |
| `--spike` | `0.5` | Darbe eşiği |
| `--still` | `0.1` | Hareketsizlik eşiği |
| `--still-secs` | `8` | Darbeden sonra gereken hareketsizlik süresi (sn) |
| `--cooldown` | `300` | İki mail arasındaki en kısa süre (sn) |
| `--calibrate` | | Her saniye hareket seviyesini yazdırır |
| `--dry-run` | | Mail göndermez, sadece ekrana yazar |

## Bilinen sınırlar

- Boş oda ile hareketsiz yatan kişi aynı görünür. Bu yüzden algılama "darbe + hareketsizlik" sırasına dayanır.
- Odada birden fazla kişi veya evcil hayvan varsa yanlış alarm artar.
- Mobilya yeri değişince yeniden kalibrasyon gerekir.
- E-posta FormSubmit adlı üçüncü taraf servise bağlıdır. Mail adresiniz bu servise gönderilir.

## Test

```sh
python3 -m unittest -v
```

## Lisans

MIT
