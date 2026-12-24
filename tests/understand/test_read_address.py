"""Read the address ourselves: house, landmark and pincode, without the AI. Every address here is made up."""
import pytest

from app.understand.read_address import Found, missing, read

PHONE = "99999 99999"


@pytest.mark.parametrize("text, house, landmark, pincode", [
    ("Flat 12, Rose Apartments, near City Mall, Mumbai 400013", "Flat 12, Rose Apartments, Mumbai", "City Mall", "400013"),
    ("Wrong address. It is C-4, Lake View Road, landmark Big Bazaar, 560034", "C-4, Lake View Road", "Big Bazaar", "560034"),
    ("House no is missing. H.No. 7/2, Tilak Nagar, opposite Metro Station, pin 400 013",
     "H.No. 7/2, Tilak Nagar", "Metro Station", "400013"),
    ("pata galat hai. Makan 21, Gandhi Gali, Shiv Mandir ke paas, pincode 400013", "Makan 21, Gandhi Gali", "Shiv Mandir", "400013"),
    ("पता गलत है। मकान 21, गांधी गली, शिव मंदिर के पास, पिनकोड ४०००१३", "मकान 21, गांधी गली", "शिव मंदिर", "400013"),
    ("முகவரி தவறு. Door 5, Lake Street, Post Office அருகில், பின்கோடு 560034", "Door 5, Lake Street", "Post Office", "560034"),
    ("Flat 12,\nRose Apartments\nNear City Mall\nMumbai - 400013", "Flat 12, Rose Apartments, Mumbai", "City Mall", "400013"),
    ("my address is 12/B Rose Street, opp. City Mall, 400013", "12/B Rose Street", "City Mall", "400013"),
    ("2nd floor, Rose House, MG Road, behind City Mall, 400013", "2nd floor, Rose House, MG Road", "City Mall", "400013"),
    ("near City Mall, 12, Rose Street, 400013. Please come tomorrow evening.", "12, Rose Street", "City Mall", "400013"),
])
def test_a_full_address_is_read_in_one_go(text, house, landmark, pincode):
    found = read(text)
    assert found == Found(house=house, landmark=landmark, pincode=pincode)
    assert missing(found) is None


def test_landmark_bus_stop_is_a_landmark():
    assert read("Flat 3, Hill Road, landmark Bus Stop, 400013").landmark == "Bus Stop"


def test_when_parts_are_missing_we_ask_for_one_at_a_time():
    found = read("near the big temple, you know it")
    assert (found.landmark, missing(found)) == ("big temple", "house")
    found = read("Sharma Niwas, MG Road", found, asked="house")
    assert (found.house, missing(found)) == ("Sharma Niwas, MG Road", "pincode")
    found = read("400013", found, asked="pincode")
    assert found == Found(house="Sharma Niwas, MG Road", landmark="big temple", pincode="400013")
    assert missing(found) is None


def test_a_wrong_pincode_is_noticed_and_the_next_one_replaces_it():
    found = read("Flat 12, Rose Apartments, near City Mall, pincode 40001")
    assert (found.pincode, found.bad_pincode, missing(found)) == (None, "40001", "pincode")
    found = read("sorry, 400013 hai", found, asked="pincode")
    assert (found.pincode, found.bad_pincode, found.house) == ("400013", None, "Flat 12, Rose Apartments")


def test_a_wrong_pincode_on_its_own_is_noticed():
    assert read("pincode 56003").bad_pincode == "56003"


def test_a_corrected_part_replaces_only_that_part():
    found = read("Flat 12, Rose Apartments, near City Mall, 400013")
    assert read("no, near Hill School", found) == Found(house="Flat 12, Rose Apartments", landmark="Hill School", pincode="400013")


@pytest.mark.parametrize("text", [
    "yes", "STOP", "kal shaam ko aana", "come tomorrow at 5 pm", f"call me on {PHONE}", f"+91 {PHONE}",
    "give me 20% discount", "House no is missing", "mere paas cash nahi tha", "aap ke paas UPI hai?",
    "I will pay Rs 45000", "I paid ₹450000 already", "order DLV0400013 where is it", "2 din baad", "T20 match kaun jeeta?",
])
def test_a_message_without_an_address_gives_nothing(text):
    assert read(text) == Found()


def test_a_phone_number_next_to_the_address_is_not_part_of_it():
    found = read(f"Flat 12, Rose Apartments, {PHONE}, near City Mall, 400013")
    assert found == Found(house="Flat 12, Rose Apartments", landmark="City Mall", pincode="400013")


def test_a_very_long_message_does_not_slow_us_down():
    read("near " * 200 + "1, " * 200)


WHOLE = Found(house="Flat 12, Rose Apartments", landmark="City Mall", pincode="400013")


@pytest.mark.parametrize("text, landmark", [
    ("I told you, Hill School is the landmark! Bring the parcel today", "Hill School"),
    ("Hill School landmark hai", "Hill School"),
    ("அப்பதான் சொன்னேனே, Hill School லேண்ட்மார்க்னு! இன்னைக்கு மதியமே பார்சலைக் கொண்டு வாங்க.", "Hill School"),
    ("நன்று, Hill Schoolதான் லேண்ட்மார்க். திங்கள்கிழமை மதியம் கொண்டு வந்து கொடுங்க!", "Hill School"),
    ("Hill School nu sonnen la, adhukku aprm Tuesday morning ku than parcel varanum.", "Hill School"),
    ("Hill School है, और पार्सल कल सुबह भेजिए", "Hill School"),
    ("Hill School, please deliver on Friday evening", "Hill School"),
    ("Landmark toh pehle hi bataya tha, Hill School hai.", "Hill School"),
    ("I told you the landmark already, it is Hill School", "Hill School"),
    ("Hill School kittai", "Hill School"),          # kittai and pakkathula: near
    ("Hill School pakkathula", "Hill School"),
    ("Hill School da sonnenla", "Hill School"),
])
def test_what_they_say_about_the_parcel_is_not_part_of_the_landmark(text, landmark):
    assert read(text, Found(house="Flat 12", pincode="400013"), asked="landmark").landmark == landmark


@pytest.mark.parametrize("text", [
    "Flat 12, Rose Apartments, landmark City Mall hai aur pincode 400013 hai.",
    "Flat 12, Rose Apartments, City Mall லேண்ட்மார்க், பின்கோடு 400013. இன்னைக்கு மதியம் கொண்டு வந்து கொடுங்க.",
    "Flat 12, Rose Apartments, லேண்ட்மார்க்: City Mall, பின்கோடு: 400013.",
    "Flat 12, Rose Apartments, லேண்ட்மார்க் City Mall, 400013",
    "Flat 12, Rose Apartments, City Mall, 400013",  # nobody writes "landmark", but a mall is one
    "Flat 12, Rose Apartments, near City Mall, 400013, come friday evening",
    "Flat 12, Rose Apartments, paas mein City Mall hai, aur pincode hai 400013.",
    "Flat 12, Rose Apartments, पास में City Mall है, और पिनकोड है 400013।",
    "Flat 12, Rose Apartments, tomorrow by 5 is fine, near City Mall, 400013",
    "Flat 12, Rose Apartments, evening at 6 please, near City Mall, 400013",
])
def test_a_full_address_without_the_words_around_it(text):
    assert read(text) == WHOLE


@pytest.mark.parametrize("text", ["i already gave it its B-204, Lake Road", "मेरा मकान नंबर और सड़क का नाम B-204, Lake Road है",
                                  "Mera house number aur street B-204, Lake Road hai.", "house no and road is B-204, Lake Road"])
def test_the_words_before_the_house_number_are_left_out(text):
    assert read(text, asked="house").house == "B-204, Lake Road"


@pytest.mark.parametrize("name", ["Bata Showroom", "Bola Temple", "Paas Wali Dukaan"])
def test_a_landmark_that_sounds_like_told_you_stays(name):
    assert read(f"Flat 12, Rose Apartments, near {name}, 400013").landmark == name


def test_a_whole_new_address_replaces_the_old_one():
    wrong = Found(house="Flat 12, Rose Apartments", landmark="told you already, near the big one", pincode="400013")
    assert read("No! Flat 12, Rose Apartments, City Mall, 400013", wrong) == WHOLE
    assert read("no, it is Flat 9, Rose Apartments, 400013", wrong).landmark is None  # so we ask, and don't show the old one


def test_a_new_house_and_street_replace_only_those(text="No, B-204, Example Residency, Lake Road"):
    for said in (text.removeprefix("No, "), text):
        assert read(said, WHOLE) == Found("B-204, Example Residency, Lake Road", "City Mall", "400013")


@pytest.mark.parametrize("text", ["5, tomorrow evening, please", "ok, 2, friday morning only", "yes, 26, saturday", "no, 5 pm, tomorrow"])
def test_a_number_with_a_time_is_not_a_new_house(text):
    assert read(text, WHOLE) == WHOLE


def test_a_house_after_the_landmark_still_keeps_the_landmark():
    found = read("landmark Bus Stop")
    assert read("Flat 12, Rose Apartments, 400013", found) == Found("Flat 12, Rose Apartments", "Bus Stop", "400013")


@pytest.mark.parametrize("street", ["Shaniwar Peth", "Morning Glory Apartments", "Evening Star Building", "Friday Market Road", "Shaam Nagar",
                                    "शाम नगर", "Vaanga Street", "Bank Road", "Old School Lane", "Kittappa Road", "Pakkam Street", "Lake Road, Model Colony", "Today Heights"])
def test_a_street_that_sounds_like_a_time_or_a_landmark_stays(street):
    found = read(f"Flat 3, {street}, near City Mall, 411030")
    assert found == Found(f"Flat 3, {street}", "City Mall", "411030")


@pytest.mark.parametrize("text, house", [
    ("B wing, flat 9, Test Residency, near metro, 560034", "B wing, flat 9, Test Residency"),
    ("Tower 4, flat 1202, Test Heights, near City Mall, 560034", "Tower 4, flat 1202, Test Heights"),
    ("Block C, House 7, 5th Main, near temple, 560034", "Block C, House 7, 5th Main"),
    ("wing B, 204, Test Residency, near metro 560034", "wing B, 204, Test Residency")])
def test_a_wing_or_a_tower_in_front_of_the_flat_is_kept(text, house):
    assert read(text).house == house


def test_a_wing_alone_is_no_house_yet():
    assert missing(read("B wing, near metro, 560034")) == "house"


@pytest.mark.parametrize("text", ["house number is 45 Rose Villa, near City Bank, pincode 560034", "mera ghar number hai 45 Rose Villa, near City Bank, 560034"])
def test_the_house_number_is_45(text):
    found = read(text)
    assert "45 Rose Villa" in found.house and found.landmark == "City Bank" and found.pincode == "560034"


RUN_TOGETHER = [
    "address galat hai flat 302 example apartments sector 14 city bank ke paas 560034",
    "302 example apartments sector 14 city bank ke paas 560034",
    "house no 12 gandhi road shiv mandir ke paas 560034",
    "पता गलत है मकान नंबर 12 गांधी रोड शिव मंदिर के पास 560034",
    "முகவரி தவறு வீட்டு எண் 12 காந்தி சாலை சிட்டி பேங்க் அருகில் 560034",
    "vettu en 12 gandhi salai city bank pakkathula 560034",
    "near city bank flat 302 example apartments sector 14 560034",
    "12 gandhi road temple ke paas 560034", "flat 302 city bank ke paas 560034"]


@pytest.mark.parametrize("text", RUN_TOGETHER)
def test_when_the_parts_run_together_we_guess_nothing_and_ask_for_each(text):
    found = read(text)
    assert (found.house, found.landmark, found.pincode) == (None, None, "560034") and missing(found) == "house"
    assert "12" in found.mixed or "302" in found.mixed  # kept for a moment, so it can be hidden from the AI
    found = read("flat 302 example apartments sector 14", found, asked="house")
    assert (missing(found), found.mixed) == ("landmark", None)
    assert read("city bank ke paas", found, asked="landmark") == Found("flat 302 example apartments sector 14", "city bank", "560034")


def test_a_whole_new_address_that_runs_together_leaves_nothing_of_the_old_one():
    found = read("no, flat 9 rose villa gandhi road city bank ke paas", WHOLE)
    assert (found.house, found.landmark, found.pincode) == (None, None, "400013")


@pytest.mark.parametrize("text, landmark", [
    ("Flat 12, Rose Apartments, sector 14 metro station gate 2 ke paas, 400013", "sector 14 metro station gate 2"),
    ("Flat 12, Rose Apartments, near shop no 5 main market road, 400013", "shop no 5 main market road"),
    ("Flat 12 Rose Apartments near sector 14 metro station gate 2 400013", "sector 14 metro station gate 2"),
    ("sector 14 metro station ke paas", "sector 14 metro station"), ("gate no 2 ke paas", "gate no 2"), ("near 2nd cross temple", "2nd cross temple")])
def test_a_landmark_with_a_number_in_its_name_stays(text, landmark):
    found = read(text)
    assert (found.landmark, found.mixed) == (landmark, None)


def test_a_long_landmark_with_a_number_stays_when_we_have_the_house():
    house = Found(house="Flat 12, Rose Apartments", pincode="400013")
    assert read("sector 14 metro station gate 2 ke paas", house, asked="landmark").landmark == "sector 14 metro station gate 2"


def test_a_time_is_never_taken_for_an_address_that_runs_together():
    assert read("Thursday 11 am suits me, not before", asked="landmark").mixed is None
