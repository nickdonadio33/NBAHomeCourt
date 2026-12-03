from nba_api.stats.endpoints import leaguegamefinder

# get games from the 2023-24 NBA regular season
finder = leaguegamefinder.LeagueGameFinder(
    season_nullable="2023-24",
    season_type_nullable="Regular Season",
    league_id_nullable="00",   # "00" means NBA (not WNBA or G League)
)

# Turn the result into a table
games = finder.get_data_frames()[0]

# table size 
print(games.shape)

# first 10 rows of the table
print(games[["GAME_DATE", "TEAM_ABBREVIATION", "MATCHUP", "WL", "PTS"]].head(10))

# Keep only the rows where the team was at home ("vs." in the matchup)
home = games[games["MATCHUP"].str.contains("vs.")]

print("Home games:", len(home))

# Win percentage for home games
print("Home win %:", (home["WL"] == "W").mean())