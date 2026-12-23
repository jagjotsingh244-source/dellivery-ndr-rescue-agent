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
