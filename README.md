# Vinyyliseuranta – upotettava Discogs-sivu

Yksi sivu, jossa on kolme välilehteä. Kaikki koskee vain vinyylejä.

- **Oma kokoelma:** mitkä vinyylit ovat nousseet ja mitkä laskeneet hinnaltaan
- **Kotimaiset:** Suomessa julkaistut vinyylit, viisi näkymää:
  halutuimmat, kuumimmat, kiinnostus kasvaa, harvinaiset ja hintakehitys
- **Ei hintatietoja:** kokoelmasi vinyylit, joita kukaan ei juuri nyt myy Discogsissa

Hinnat ja toivelistamäärät haetaan Discogsista joka yö, ja ne tallentuvat talteen. Discogs ei anna
historiaa itse, joten **nousut, laskut ja "kiinnostus kasvaa" alkavat näkyä noin viikon päästä**.
Halutuimmat, kuumimmat, harvinaiset ja hinnattomat näkyvät heti ensimmäisen ajon jälkeen.

Kaikki pyörii ilmaiseksi GitHubissa: GitHub hakee tiedot joka yö ja näyttää sivun, jonka upotat
kotisivuillesi.

---

## 1. Luo GitHub-tili (5 min)

1. Mene osoitteeseen **github.com** ja valitse **Sign up**.
2. Anna sähköposti, salasana ja käyttäjätunnus. Käyttäjätunnus näkyy sivun osoitteessa
   (`käyttäjätunnus.github.io`), joten valitse sellainen, jonka kehtaat näyttää.
3. Vahvista sähköposti. Ilmainen tili (Free) riittää.

## 2. Hae Discogs-token (1 min)

discogs.com → oikean yläkulman valikko → **Settings → Developers → Generate new token**.
Kopioi token talteen. Se on kuin salasana, joten älä laita sitä mihinkään tiedostoon.

Tarkista samalla, että kokoelmasi on julkinen: **Settings → Privacy**.

## 3. Luo repo ja lataa tiedostot (3 min)

1. GitHubissa oikean yläkulman **+** → **New repository**.
2. Nimeksi esim. `vinyylit`. Valitse **Public** ja paina **Create repository**.
3. Valitse avautuvalta sivulta **uploading an existing file**.
4. Pura zip omalle koneellesi ja vedä **kaikki tiedostot ja kansiot** selainikkunaan.
   Kansiot `.github` ja `data` ovat mukana.
   *Jos `.github`-kansio ei näy koneellasi:* se on piilokansio. Macissa näet sen Finderissa
   painamalla Cmd + Shift + piste, Windowsissa Resurssienhallinnassa Näytä → Piilotetut kohteet.
5. Paina **Commit changes**.

Tarkista, että repossa näkyy kansio `.github/workflows`. Jos se puuttuu, automaattinen päivitys ei käynnisty.

## 4. Asetukset (2 min)

Repon **Settings → Secrets and variables → Actions**:

- **Secrets**-välilehti → **New repository secret**
  - Name: `DISCOGS_TOKEN`, Secret: Discogs-tokenisi
- **Variables**-välilehti → **New repository variable**
  - `DISCOGS_USERNAME` = Discogs-käyttäjätunnuksesi
  - (valinnainen) `DISCOGS_CURRENCY` = `EUR`, joka on myös oletus
  - (valinnainen) `FI_WANTED` = montako halutuinta kotimaista seurataan, oletus 300
  - (valinnainen) `FI_HOT` = montako kuuminta kotimaista seurataan, oletus 100

## 5. Ensimmäinen ajo

Repon **Actions**-välilehti → jos GitHub kysyy, salli workflowt → valitse vasemmalta
**Päivitä vinyylitiedot** → **Run workflow**.

Ajo kestää noin minuutin 55 levyä kohden, koska Discogs sallii 60 hakua minuutissa. Esimerkiksi
500 levyn kokoelma ja 400 kotimaista vievät noin 17 minuuttia. Tämän jälkeen ajo toistuu itsestään joka yö.

## 6. Sivu näkyviin

Repon **Settings → Pages** → Source: **Deploy from a branch** → Branch: `main`, kansio `/ (root)` → **Save**.
Parin minuutin päästä sivu on osoitteessa `https://KÄYTTÄJÄTUNNUS.github.io/vinyylit/`.

Ulkoasun näkee heti esimerkkidatalla: `https://KÄYTTÄJÄTUNNUS.github.io/vinyylit/?demo=1`

---

## Upotus kotisivuille

```html
<iframe src="https://KÄYTTÄJÄTUNNUS.github.io/vinyylit/"
        id="vinyylit" title="Vinyyliseuranta" loading="lazy"
        style="width:100%;border:0;height:900px"></iframe>

<!-- valinnainen: korkeus säätyy sisällön mukaan -->
<script>
addEventListener("message", e => {
  if (e.data && e.data.vinyyliWidgetHeight)
    document.getElementById("vinyylit").style.height = e.data.vinyyliWidgetHeight + "px";
});
</script>
```

Osoitteen perään voi lisätä asetuksia, esim. `?theme=dark&tab=fi`:

| Parametri | Merkitys | Oletus |
|---|---|---|
| `tab` | aloitusvälilehti: `oma`, `fi` tai `nop` | `oma` |
| `view` | kotimaisten näkymä: `wanted`, `hot`, `rising`, `rare`, `price` | `wanted` |
| `period` | vertailujakso päivinä: 7, 30, 90 tai 365 | 30 |
| `n` | nousseet/laskeneet-listojen pituus | 8 |
| `theme` | `dark` tummalle sivulle | vaalea |
| `title` | otsikko | Vinyyliseuranta |

## Hyvä tietää

- **Hinta** on halvin myynnissä oleva kappale, ei toteutunut kauppahinta. Sivu tasoittaa
  heiluntaa 7 päivän keskiarvolla.
- **Kotimaiset** ovat Discogsissa julkaisumaaksi Suomi merkittyjä vinyylejä. Seurannassa ovat
  halutuimmat (oletus 300) ja kuumimmat (oletus 100). "Harvinaiset" ja "Kiinnostus kasvaa" lasketaan
  näistä. Levy putoaa seurannasta, jos se ei ole ollut kummallakaan listalla 60 päivään.
- **Ei hintatietoja** päivittyy joka yö. Levy poistuu listalta, kun joku laittaa sen myyntiin.
- Historia säilyy päivän tarkkuudella neljä kuukautta ja sen jälkeen viikon tarkkuudella.
