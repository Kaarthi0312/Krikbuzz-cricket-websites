import random

SQUADS = {
    "Coastal Sharks": "Arun Dev Kiran Manoj Nitin Pavan Ravi Sanjay Tarun Uday Vimal",
    "Desert Falcons": "Aamir Bilal Danish Farhan Imran Junaid Kabir Nadeem Rehan Salman Zaid",
    "Hill Riders": "Ajay Bharat Chetan Deepak Gaurav Harish Jatin Lokesh Mohit Naveen Om",
    "River Kings": "Anand Balu Dinesh Ganesh Hari Karthik Mani Prabhu Senthil Vel Yogesh",
    "City Strikers": "Akash Bobby Cyril Denzil Elroy Felix Glen Ivan Joel Kevin Leon",
    "Forest Tigers": "Abhi Biju Girish Jeevan Kishore Madhu Naren Prakash Rakesh Suresh Vinod",
}

def teams_for(cycle):
    """(batting first, batting second). Every 3 matches use all 6 teams once, in random order."""
    round_no, slot = divmod(cycle - 1, 3)
    names = list(SQUADS)
    random.Random(round_no).shuffle(names)  # same cycle gives the same teams after a restart
    return names[slot * 2], names[slot * 2 + 1]

def players(team):
    return SQUADS[team].split()