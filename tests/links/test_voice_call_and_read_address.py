"""Voice call + Read the address ourselves: what a browser hears has number words and no commas, and our code still finds each part."""
import pytest

from app.channels.voice_call import as_typed
from app.understand.hide_personal_data import hide
from app.understand.read_address import read

NOBODY = {"customer": {"name": "Asha Test"}, "address": {}}


@pytest.mark.parametrize("heard, house, landmark, pincode", [
    ("my new address is flat number twelve test towers lake road near city bank pincode five six double zero three four",
     "flat number 12 test towers lake road", "city bank", "560034"),
    ("the house number is 45 rose villa mg road and the landmark is city bank and pincode is 560 034", "house 45 rose villa mg road", "city bank", "560034"),
    ("house 45 gandhi road city bank ke paas pincode 5 6 0 0 3 4", "house 45 gandhi road", "city bank", "560034"),
    ("मकान नंबर 45 गांधी रोड सिटी बैंक के पास पिनकोड पांच छह शून्य शून्य तीन चार", "मकान नंबर 45 गांधी रोड", "सिटी बैंक", "560034"),
    ("வீடு எண் 45 காந்தி ரோடு சிட்டி பேங்க் அருகில் பின்கோடு 560034", "வீடு எண் 45 காந்தி ரோடு", "சிட்டி பேங்க்", "560034")])
def test_a_whole_address_in_one_breath(heard, house, landmark, pincode):
    typed = as_typed(heard, "address")
    found = read(typed)
    assert (found.house, found.landmark, found.pincode) == (house, landmark, pincode)
    covered = hide(typed, NOBODY, "address")
    assert not any(word in covered for word in (house, landmark, pincode, "45", "rose", "gandhi", "गांधी", "காந்தி"))
