"""First passwords. An admin says one to a person, who then chooses their own."""

import secrets

WORDS = """
acorn amber apple april arrow autumn badge bamboo banner barley basil basket beach bell berry
birch biscuit blanket bridge bright bronze brook brush bucket butter button cabin cactus camera
candle canoe carpet carrot castle cedar cherry chimney circle clay cliff clover cloud coast
cocoa comet copper coral corner cotton cradle crayon cricket crystal curtain daisy dancer desert
dolphin dragon drawer eagle easel ember engine fabric falcon feather fern ferry fiddle field
finger flame flower forest fountain garden garlic ginger glacier goose granite grape gravel
hammer harbour harvest hazel hedge helmet heron hollow honey island ivory jacket jasmine jigsaw
jungle kettle kitten ladder lagoon lantern laurel lemon lentil lilac linen lizard magnet mango
maple marble market meadow melon mirror mitten morning mountain napkin needle nutmeg oasis ocean
olive onion orange orchard otter paddle panda paper parrot pebble pencil pepper piano pigeon
pillow planet plum pocket pond poppy potato puddle pumpkin puzzle quilt rabbit radish rain raven
ribbon river robin rocket saddle saffron sailor salmon sandal scarf season shadow shell silver
sparrow spinach spoon spring stable stone summer sunset swan table teapot thimble thunder tiger
timber tomato towel tractor tulip tunnel turtle umbrella valley velvet violet violin waffle
wagon walnut water whistle willow window winter yellow
""".split()


def first_password() -> str:
    """Easy to say on the phone. It works for a few days and only once."""
    words = [secrets.choice(WORDS) for _ in range(3)]
    return "-".join([*words, str(10 + secrets.randbelow(90))])
