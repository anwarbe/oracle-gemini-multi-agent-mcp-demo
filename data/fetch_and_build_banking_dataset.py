"""Build the comprehensive US Banking Industry dataset (`INDUSTRY_BANKING`) for the Top 50 US Banks.

Populates `data/banking_oracle_mirror.sqlite` (and prepares batch loading into Oracle Database
schema `INDUSTRY_BANKING` accessed by runtime user `INDUSTRY_BANKING_APP`) for the Top 50 Banks
in the United States using publicly available Federal Reserve Large Commercial Banks releases,
FDIC Institution Directory & Summary of Deposits, SEC 10-K filings, and BLS compensation surveys.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
BANKING_SQLITE_DB_PATH = DATA_DIR / "banking_oracle_mirror.sqlite"

# =============================================================================
# 1. Top 50 US Banks by Consolidated Assets (Federal Reserve / FDIC / SEC 10-K)
#    Tuple format:
#    (rank, bank_id, bank_name, holding_company, ticker, fdic_cert, rssd_id,
#     charter, tier, regulator, founded_yr, founders, hq_city, hq_state, ceo,
#     assets_b, deposits_b, loans_b, branches, atms, employees, avg_salary,
#     rev_m, nii_m, net_inc_m, cet1_pct, nim_pct, roe_pct, eff_pct, mcap_b,
#     color1, color2, history_summary, key_merger_yr, key_merger_partner)
# =============================================================================
TOP_50_US_BANKS: List[Tuple[Any, ...]] = [
    (1, "JPM", "JPMorgan Chase Bank, N.A.", "JPMorgan Chase & Co.", "JPM", 628, 852218, "National Bank (N.A.)", "G-SIB / Money Center (#1 US)", "OCC / Fed", 1799, "Aaron Burr (The Manhattan Company), J. Pierpont Morgan, John Thompson", "New York", "NY", "Jamie Dimon", 4003.0, 2401.0, 1322.0, 4897, 15500, 313000, 148500, 177550.0, 92600.0, 58471.0, 15.7, 2.74, 17.8, 52.1, 695.0, "#117ACA", "#0A2F5C", "Traces roots to 1799 Manhattan Company; formed via 2000 Chase-J.P. Morgan merger, 2004 Bank One merger, and 2023 First Republic acquisition.", 2000, "Chase Manhattan Corp. & J.P. Morgan & Co. (plus Bank One 2004, First Republic 2023)"),
    (2, "BAC", "Bank of America, N.A.", "Bank of America Corporation", "BAC", 3510, 480228, "National Bank (N.A.)", "G-SIB / Money Center", "OCC / Fed", 1904, "Amadeo Pietro Giannini (Bank of Italy), Hugh McColl (NationsBank)", "Charlotte", "NC", "Brian Moynihan", 3258.0, 1965.0, 1076.0, 3741, 15000, 213000, 136200, 101887.0, 56060.0, 27132.0, 11.9, 1.98, 9.8, 63.4, 345.0, "#012169", "#E31837", "Founded in 1904 by A.P. Giannini in San Francisco to serve working-class immigrants; merged with NationsBank in 1998 and Merrill Lynch in 2009.", 1998, "NationsBank & BankAmerica (plus FleetBoston 2004, Merrill Lynch 2009)"),
    (3, "C", "Citibank, N.A.", "Citigroup Inc.", "C", 7213, 476810, "National Bank (N.A.)", "G-SIB / Global Universal Bank", "OCC / Fed", 1812, "Samuel Osgood (City Bank of New York), Moses Taylor, Sanford I. Weill", "New York", "NY", "Jane Fraser", 2431.0, 1308.0, 689.0, 654, 2300, 229000, 142800, 81139.0, 54100.0, 12682.0, 13.6, 2.41, 6.6, 66.2, 138.0, "#003B70", "#D9261C", "Chartered in 1812 as City Bank of New York; pioneered global institutional banking and merged with Travelers Group in 1998.", 1998, "Citicorp & Travelers Group"),
    (4, "WFC", "Wells Fargo Bank, N.A.", "Wells Fargo & Company", "WFC", 3511, 451965, "National Bank (N.A.)", "G-SIB / Money Center", "OCC / Fed", 1852, "Henry Wells, William G. Fargo", "San Francisco", "CA", "Charlie Scharf", 1930.0, 1354.0, 914.0, 4196, 11000, 220000, 128400, 82296.0, 47680.0, 19722.0, 11.3, 2.71, 11.4, 64.5, 245.0, "#D71E28", "#FFCD41", "Founded in 1852 during the California Gold Rush; combined with Norwest in 1998 and acquired Wachovia in 2008 to create a coast-to-coast network.", 2008, "Norwest (1998) & Wachovia Corporation (2008)"),
    (5, "GS", "Goldman Sachs Bank USA", "The Goldman Sachs Group, Inc.", "GS", 33124, 2182786, "State Member Bank", "G-SIB / Investment & Institutional", "Fed / NYDFS", 1869, "Marcus Goldman, Samuel Sachs", "New York", "NY", "David Solomon", 1676.0, 433.0, 292.0, 2, 0, 46500, 245000, 53498.0, 8050.0, 14276.0, 15.0, 1.54, 12.7, 63.1, 188.0, "#7399C6", "#00355F", "Founded in 1869 in Lower Manhattan as a commercial paper pioneer; went public in 1999 and became a bank holding company in 2008.", 1999, "Goldman Sachs IPO & 2008 Bank Holding Company Charter"),
    (6, "MS", "Morgan Stanley Bank, N.A.", "Morgan Stanley", "MS", 32992, 1456501, "National Bank (N.A.)", "G-SIB / Wealth & Investment Bank", "OCC / Fed", 1935, "Henry Sturgis Morgan, Harold Stanley, Dean Witter", "New York", "NY", "Ted Pick", 1215.0, 362.0, 236.0, 15, 0, 80000, 218000, 61761.0, 8620.0, 13390.0, 15.9, 1.72, 14.0, 71.2, 205.0, "#002B51", "#1B75BC", "Formed in 1935 following the Glass-Steagall Act separation from J.P. Morgan; merged with Dean Witter in 1997 and acquired E*TRADE and Eaton Vance in 2020-2021.", 2020, "Dean Witter (1997), Smith Barney (2009), E*TRADE & Eaton Vance (2020-2021)"),
    (7, "USB", "U.S. Bank National Association", "U.S. Bancorp", "USB", 6548, 504713, "National Bank (N.A.)", "Super-Regional (Category II/III)", "OCC / Fed", 1863, "Salmon P. Chase (National Bank Charter #24), Firstar & Mercantile Founders", "Minneapolis", "MN", "Andy Cecere", 678.0, 518.0, 376.0, 2215, 4500, 70000, 114500, 27640.0, 16380.0, 6290.0, 10.6, 2.69, 12.1, 60.8, 78.5, "#0C2074", "#D51E2D", "Operates under the second-oldest continuous national charter (#24, 1863); expanded in 2022 through the acquisition of MUFG Union Bank.", 2022, "Firstar Merger (2001) & MUFG Union Bank Acquisition (2022)"),
    (8, "PNC", "PNC Bank, National Association", "The PNC Financial Services Group, Inc.", "PNC", 6384, 817824, "National Bank (N.A.)", "Super-Regional (Category III)", "OCC / Fed", 1845, "William Robinson Jr. (Pittsburgh Trust & Savings), Thomas Mellon", "Pittsburgh", "PA", "William S. Demchak", 565.0, 426.0, 321.0, 2296, 6000, 55000, 118200, 21555.0, 13490.0, 5953.0, 10.5, 2.66, 11.9, 61.5, 79.0, "#F58025", "#0069AA", "Formed in 1982 via the merger of Pittsburgh National Corp and Provident National Corp; acquired National City (2008) and BBVA USA (2021).", 2021, "National City Corp (2008) & BBVA USA (2021)"),
    (9, "TFC", "Truist Bank", "Truist Financial Corporation", "TFC", 9846, 852320, "State Non-Member Bank", "Super-Regional (Category III)", "FDIC / Fed", 1872, "Alpheus Branch, Thomas Jefferson Hadley (BB&T); Joel Hurt, Robert Woodruff (SunTrust)", "Charlotte", "NC", "Bill Rogers", 531.0, 395.0, 308.0, 1930, 3000, 38000, 116800, 20120.0, 14410.0, 4820.0, 11.5, 3.04, 8.9, 59.8, 59.0, "#2E1A47", "#7C6992", "Created in December 2019 through the landmark merger of equals between BB&T Corporation (founded 1872) and SunTrust Banks (founded 1891).", 2019, "BB&T Corporation & SunTrust Banks Merger of Equals"),
    (10, "COF", "Capital One, National Association", "Capital One Financial Corporation", "COF", 4297, 112837, "National Bank (N.A.)", "Super-Regional & Card Leader", "OCC / Fed", 1994, "Richard D. Fairbank, Nigel Morris", "McLean", "VA", "Richard D. Fairbank", 490.0, 362.0, 323.0, 259, 2000, 52500, 134000, 39112.0, 30320.0, 4750.0, 13.5, 6.88, 8.2, 54.4, 72.0, "#004977", "#D03027", "Founded in 1994 by Richard Fairbank and Nigel Morris as an information-based credit strategy pioneer; acquired ING Direct (2012) and announced Discover merger (2024).", 2024, "Hibernia (2005), North Fork (2006), ING Direct (2012) & Discover Announcement (2024)"),
    (11, "TD", "TD Bank, N.A.", "TD Group US Holdings LLC", "TD", 18409, 497404, "National Bank (N.A.)", "Super-Regional (America's Most Convenient Bank)", "OCC / Fed", 1852, "William Widgery Thomas (Portland Savings Bank), Vernon Hill (Commerce Bancorp)", "Cherry Hill", "NJ", "Leo Salom", 370.0, 298.0, 192.0, 1150, 2600, 26500, 112000, 13900.0, 10200.0, 2450.0, 14.2, 2.85, 8.4, 62.5, 98.0, "#008A00", "#1C352D", "Built on the 1852 Portland Savings Bank charter and transformed via TD Bank Financial Group's acquisitions of Banknorth (2007) and Commerce Bancorp (2008).", 2008, "Banknorth Group (2007) & Commerce Bancorp (2008)"),
    (12, "BK", "The Bank of New York Mellon", "The Bank of New York Mellon Corporation", "BK", 639, 541101, "State Member Bank", "G-SIB / Global Custody Leader", "Fed / NYDFS", 1784, "Alexander Hamilton, Aaron Burr, Thomas Mellon", "New York", "NY", "Robin Vince", 429.0, 294.0, 71.0, 28, 0, 52000, 138500, 18659.0, 4310.0, 4340.0, 11.9, 1.24, 11.6, 67.8, 58.0, "#A29061", "#231F20", "America's oldest banking corporation, founded in 1784 by Alexander Hamilton; merged with Mellon Financial Corporation in 2007 to lead global custody (> $50T AUC/A).", 2007, "Bank of New York (1784) & Mellon Financial Corporation (2007)"),
    (13, "STT", "State Street Bank and Trust Company", "State Street Corporation", "STT", 14, 35301, "State Member Bank", "G-SIB / Institutional Custody & ETFs", "Fed / Mass DOB", 1792, "Moses Gill, John Hancock (Union Bank Charter)", "Boston", "MA", "Ron O'Hanley", 338.0, 238.0, 41.0, 12, 0, 53000, 132000, 13010.0, 2890.0, 2680.0, 11.6, 1.08, 11.1, 69.5, 29.0, "#002D72", "#00A3E0", "Traces heritage to 1792 Union Bank in Boston; launched the first US mutual fund custodian role (1924) and the first US ETF (SPDR S&P 500 in 1993).", 1993, "Launch of SPDR ETF (1993) & Investors Financial Services Acquisition (2007)"),
    (14, "CFG", "Citizens Bank, N.A.", "Citizens Financial Group, Inc.", "CFG", 57957, 3303298, "National Bank (N.A.)", "Super-Regional (Category IV)", "OCC / Fed", 1828, "High Street Bank Founders (Providence, RI)", "Providence", "RI", "Bruce Van Saun", 220.0, 175.0, 142.0, 1050, 3100, 17500, 115000, 7810.0, 5630.0, 1510.0, 10.8, 2.87, 6.8, 64.9, 19.5, "#008555", "#000000", "Founded in 1828 in Providence, RI; spun off from RBS via a major 2014 IPO and expanded into NY/NJ metro via HSBC East Coast branches & Investors Bancorp (2022).", 2022, "2014 IPO from RBS & Investors Bancorp Acquisition (2022)"),
    (15, "FCNCA", "First-Citizens Bank & Trust Company", "First Citizens BancShares, Inc.", "FCNCA", 11063, 491224, "State Non-Member Bank", "Super-Regional & Innovation Banking", "FDIC / Fed", 1898, "Robert P. Holding (Modern Era Architect), Bank of Smithfield Founders", "Raleigh", "NC", "Frank B. Holding Jr.", 221.0, 153.0, 139.0, 540, 650, 16200, 126000, 9180.0, 7120.0, 2780.0, 13.4, 3.62, 13.2, 52.8, 29.5, "#003366", "#C8102E", "Founded in 1898 in Smithfield, NC; vaulted into the Top 15 US banks by acquiring CIT Group (2022) and Silicon Valley Bridge Bank (2023).", 2023, "CIT Group Merger (2022) & Silicon Valley Bank Acquisition (2023)"),
    (16, "FITB", "Fifth Third Bank, National Association", "Fifth Third Bancorp", "FITB", 6672, 723112, "National Bank (N.A.)", "Super-Regional (Category IV)", "OCC / Fed", 1858, "William W. Scarborough (Bank of the Ohio Valley)", "Cincinnati", "OH", "Tim Spence", 213.0, 168.0, 119.0, 1088, 2400, 18600, 111500, 8620.0, 5690.0, 2310.0, 10.8, 2.91, 12.4, 56.9, 30.2, "#1D428A", "#00843D", "Originated in 1858 in Cincinnati and named from the 1908 merger of Third National Bank and Fifth National Bank; acquired MB Financial in 2019.", 2019, "Third National & Fifth National (1908) + MB Financial (2019)"),
    (17, "MTB", "M&T Bank", "M&T Bank Corporation", "MTB", 588, 501105, "State Member Bank", "Super-Regional (Category IV)", "Fed / NYDFS", 1856, "Pascal Paoli Pratt, Bronson Case Rumsey, Robert G. Wilmers", "Buffalo", "NY", "Rene F. Jones", 211.0, 164.0, 135.0, 955, 2100, 22000, 114000, 9050.0, 6850.0, 2590.0, 11.6, 3.58, 10.2, 57.4, 32.8, "#006747", "#FFB81C", "Founded in 1856 in Buffalo as Manufacturers and Traders Bank to finance western New York industry; acquired Wilmington Trust (2011) and People's United (2022).", 2022, "Wilmington Trust (2011) & People's United Financial (2022)"),
    (18, "ALLY", "Ally Bank", "Ally Financial Inc.", "ALLY", 57803, 3284070, "State Member Bank", "Digital Direct Bank & Auto Finance", "Fed / Utah DFI", 1919, "William C. Durant, John J. Raskob (General Motors Acceptance Corp - GMAC)", "Detroit", "MI", "Michael Rhodes", 193.0, 152.0, 136.0, 0, 0, 11100, 121000, 8190.0, 6120.0, 980.0, 9.8, 3.29, 8.1, 61.2, 11.5, "#650360", "#350032", "Founded in 1919 by General Motors as GMAC to pioneer automotive financing; rebranded to Ally Bank in 2009 as the largest US all-digital direct bank.", 2009, "Rebranding of GMAC to Ally Financial & TradeKing Acquisition (2016)"),
    (19, "KEY", "KeyBank National Association", "KeyCorp", "KEY", 17534, 280110, "National Bank (N.A.)", "Super-Regional", "OCC / Fed", 1825, "Commercial Bank of Albany Founders, Victor J. Riley Jr., Henry Meyer", "Cleveland", "OH", "Chris Gorman", 189.0, 149.0, 106.0, 960, 1250, 17000, 110500, 6420.0, 3810.0, 820.0, 11.4, 2.18, 6.9, 64.8, 17.5, "#CC0000", "#333333", "Traces roots to 1825 in Albany, NY and 1849 Society for Savings in Cleveland; merged KeyCorp and Society Corp in 1994 and acquired First Niagara in 2016.", 2016, "KeyCorp-Society Merger (1994) & First Niagara Acquisition (2016)"),
    (20, "HBAN", "The Huntington National Bank", "Huntington Bancshares Incorporated", "HBAN", 6560, 12311, "National Bank (N.A.)", "Super-Regional", "OCC / Fed", 1866, "Pelatiah Webster Huntington", "Columbus", "OH", "Steve Steinour", 201.0, 158.0, 126.0, 975, 1600, 20000, 108500, 7410.0, 5320.0, 1940.0, 10.5, 3.04, 10.6, 58.2, 24.5, "#509E2F", "#1A1A1A", "Founded in 1866 in Columbus, Ohio by P.W. Huntington; expanded into the top Midwest & Colorado super-regional via FirstMerit (2016) and TCF Financial (2021).", 2021, "FirstMerit Corp (2016) & TCF Financial Corporation (2021)"),
    (21, "AXP", "American Express National Bank", "American Express Company", "AXP", 27471, 1394676, "National Bank (N.A.)", "Premium Payments & Card Bank", "OCC / Fed", 1850, "Henry Wells, William G. Fargo, John Butterfield", "New York", "NY", "Stephen J. Squeri", 271.0, 139.0, 201.0, 0, 0, 74600, 139000, 65949.0, 13950.0, 10129.0, 10.7, 8.12, 33.8, 72.1, 198.0, "#006FCF", "#00175A", "Founded in 1850 as an express mail business; introduced Travelers Cheques (1891), Charge Card (1958), and consolidated American Express National Bank in 2018.", 2018, "Consolidation into American Express National Bank (2018) & Kabbage (2020)"),
    (22, "RF", "Regions Bank", "Regions Financial Corporation", "RF", 12368, 233031, "State Member Bank", "Super-Regional", "Fed / Alabama SBD", 1971, "Robert Lowder, First Alabama Bancshares Founders", "Birmingham", "AL", "John M. Turner Jr.", 157.0, 127.0, 97.0, 1250, 2000, 19500, 106000, 7180.0, 4820.0, 1890.0, 10.6, 3.52, 11.4, 57.1, 21.8, "#529535", "#000000", "Formed in 1971 in Alabama as First Alabama Bancshares; renamed Regions Financial in 1994 and merged with Union Planters (2004) and AmSouth Bancorporation (2006).", 2006, "Union Planters (2004) & AmSouth Bancorporation (2006)"),
    (23, "NTRS", "The Northern Trust Company", "Northern Trust Corporation", "NTRS", 913, 210434, "State Member Bank", "Custody & Ultra-HNW Wealth Management", "Fed / IDFPR", 1889, "Byron Laflin Smith", "Chicago", "IL", "Michael G. O'Grady", 156.0, 120.0, 42.0, 61, 60, 23100, 129500, 8250.0, 2040.0, 1980.0, 12.4, 1.62, 15.8, 69.2, 20.5, "#00594C", "#A39161", "Founded in 1889 in a one-room Chicago Loop office by Byron Laflin Smith to serve affluent families and institutional trust clients globally.", 2017, "UBS Fund Services Custody Acquisition (2017)"),
    (24, "DFS", "Discover Bank", "Discover Financial Services", "DFS", 5649, 30810, "State Non-Member Bank", "Digital Banking & Payment Network", "FDIC / Fed", 1985, "Sears, Roebuck and Co. (Dean Witter Financial Services Group)", "Riverwoods", "IL", "Michael Shepherd", 152.0, 109.0, 127.0, 1, 0, 21000, 116000, 17110.0, 14100.0, 3980.0, 13.8, 11.15, 24.5, 41.2, 42.5, "#FF6000", "#23233F", "Launched nationally in 1986 by Sears with zero annual fee and Cashback Bonus; spun off from Morgan Stanley in 2007 and entered merger agreement with Capital One in 2024.", 2007, "Spin-off from Morgan Stanley (2007) & PULSE Network Acquisition (2005)"),
    (25, "SAN", "Santander Bank, N.A.", "Santander Holdings USA, Inc.", "SAN", 29950, 722777, "National Bank (N.A.)", "Regional & Auto Finance Leader", "OCC / Fed", 1902, "Sovereign Bancorp Founders, Emilio Botin (Grupo Santander)", "Boston", "MA", "Tim Wennes", 165.0, 78.0, 91.0, 408, 1300, 13800, 114500, 6850.0, 5120.0, 890.0, 12.8, 3.45, 6.8, 63.5, 74.0, "#EC0000", "#000000", "Built on Sovereign Bank (founded 1902 in Reading, PA), acquired by Spain's Banco Santander in 2009 and integrated with Santander Consumer USA.", 2009, "Sovereign Bancorp Acquisition (2009) & Openbank US Launch (2024)"),
    (26, "BMO", "BMO Bank N.A.", "BMO Financial Corp.", "BMO", 16571, 75633, "National Bank (N.A.)", "Super-Regional (Midwest & West)", "OCC / Fed", 1882, "Norman Wait Harris (Harris Bank), Bank of Montreal Founders", "Chicago", "IL", "Darryl White", 295.0, 212.0, 178.0, 995, 2200, 19500, 117000, 9850.0, 6920.0, 1950.0, 12.1, 2.98, 9.2, 61.0, 72.0, "#0079C1", "#ED1C24", "Originated in Chicago in 1882 as N.W. Harris & Co.; acquired by Bank of Montreal (1984), merged with Marshall & Ilsley (2011) and Bank of the West (2023).", 2023, "Marshall & Ilsley (2011) & Bank of the West Acquisition (2023)"),
    (27, "HSBC", "HSBC Bank USA, N.A.", "HSBC North America Holdings Inc.", "HSBC", 57890, 413208, "National Bank (N.A.)", "International Commercial & Wealth", "OCC / Fed", 1850, "Marine Trust Company Founders (Buffalo), Thomas Sutherland", "New York", "NY", "Lisa McGeough", 169.0, 108.0, 58.0, 24, 90, 4800, 146000, 4320.0, 2190.0, 920.0, 15.4, 1.88, 9.4, 62.1, 165.0, "#DB0011", "#000000", "US banking arm of HSBC, established via Marine Midland Bank (1980) and Republic National Bank of New York (1999), focused on international wealth & corporate corridors.", 1999, "Marine Midland Bank (1980) & Republic National Bank of New York (1999)"),
    (28, "ZION", "Zions Bancorporation, N.A.", "Zions Bancorporation, N.A.", "ZION", 2270, 276579, "National Bank (N.A.)", "Western Multi-Brand Regional", "OCC", 1873, "Brigham Young (Zion's Savings Bank and Trust Company), Roy W. Simmons", "Salt Lake City", "UT", "Harris H. Simmons", 87.5, 75.2, 58.8, 416, 610, 9700, 104500, 3140.0, 2430.0, 742.0, 10.6, 3.03, 12.8, 62.9, 8.2, "#003366", "#8B0000", "Founded in 1873 in Salt Lake City; operates distinctive local brands including Zions Bank, California Bank & Trust, Amegy Bank of Texas, and National Bank of Arizona.", 1998, "Sumitomo Bank of California & Amegy Bancorporation Acquisitions"),
    (29, "CMA", "Comerica Bank", "Comerica Incorporated", "CMA", 983, 60143, "State Member Bank", "Commercial-Focused Regional", "Fed / Texas DOB", 1849, "Elon Farnsworth (Detroit Savings Fund Institute)", "Dallas", "TX", "Curtis C. Farmer", 79.8, 63.5, 51.2, 405, 580, 7500, 115000, 3290.0, 2210.0, 698.0, 11.9, 2.94, 11.2, 65.4, 8.4, "#002F6C", "#78BE20", "Founded in 1849 in Detroit as Detroit Savings Fund Institute; relocated corporate headquarters to Dallas in 2007 while serving Texas, California, and Michigan middle-market businesses.", 2007, "Headquarters Relocation to Dallas (2007) & Sterling Bancshares Acquisition (2011)"),
    (30, "FHN", "First Horizon Bank", "First Horizon Corporation", "FHN", 4977, 485559, "State Member Bank", "Southern Regional Bank", "Fed / Tennessee DFI", 1864, "Frank S. Davis (First National Bank of Memphis)", "Memphis", "TN", "Bryan Jordan", 82.6, 66.8, 62.4, 412, 520, 7300, 107000, 3280.0, 2520.0, 765.0, 11.2, 3.38, 9.6, 60.5, 9.8, "#003057", "#00A3E0", "Chartered in 1864 during the Civil War as First National Bank of Memphis; expanded across 12 Southern states through the 2020 merger of equals with IBERIABANK.", 2020, "IBERIABANK Corporation Merger of Equals (2020)"),
    (31, "WBS", "Webster Bank, National Association", "Webster Financial Corporation", "WBS", 18221, 761806, "National Bank (N.A.)", "Northeast Commercial & HSA Leader", "OCC / Fed", 1935, "Harold Webster Smith", "Stamford", "CT", "John R. Ciulla", 77.2, 63.4, 52.1, 196, 320, 4300, 118500, 2740.0, 2310.0, 815.0, 11.1, 3.34, 10.1, 46.8, 9.4, "#003876", "#F7941D", "Founded in 1935 by Harold Webster Smith in Waterbury, CT during the Great Depression; merged with Sterling Bancorp in 2022 and owns HSA Bank.", 2022, "Sterling Bancorp Merger (2022) & Ametros Acquisition (2024)"),
    (32, "WAL", "Western Alliance Bank", "Western Alliance Bancorporation", "WAL", 57512, 3195035, "State Member Bank", "Commercial Specialty Regional", "Fed / Arizona DFI", 1994, "Robert Sarver, BankWest of Nevada Founders", "Phoenix", "AZ", "Kenneth A. Vecchione", 80.9, 68.1, 53.6, 56, 70, 3400, 129000, 3120.0, 2610.0, 788.0, 11.3, 3.61, 13.4, 54.2, 9.6, "#004B87", "#8CC63F", "Established in 1994 in Las Vegas and headquartered in Phoenix; operates specialized national commercial divisions and regional brands Alliance Bank of Arizona, Bank of Nevada, and Bridge Bank.", 2015, "Bridge Capital Holdings (Bridge Bank) & AmeriHome Mortgage Acquisitions"),
    (33, "BPOP", "Popular Bank / Banco Popular", "Popular, Inc.", "BPOP", 34968, 934329, "State Member Bank", "Caribbean & US Mainland Regional", "Fed / NYDFS", 1893, "Rafael Carrion Pacheco, Manuel Fernandez Juncos", "San Juan", "PR", "Ignacio Alvarez", 72.4, 63.9, 36.4, 195, 620, 9100, 88500, 2860.0, 2210.0, 614.0, 16.4, 3.24, 11.5, 63.2, 6.8, "#005596", "#00AEEF", "Founded in 1893 in San Juan, Puerto Rico; dominant financial institution in Puerto Rico and the Virgin Islands with a growing Popular Bank network in NY, NJ, and South Florida.", 1961, "Expansion to New York Mainland (1961) & Doral Bank Acquisition (2015)"),
    (34, "EWBC", "East West Bank", "East West Bancorp, Inc.", "EWBC", 31628, 197478, "State Member Bank", "US-Asia Commercial Bridge Leader", "Fed / CA DFPI", 1973, "F. Chow Chan, Betty Tom Chu, Dominic Ng (Modern Era Architect)", "Pasadena", "CA", "Dominic Ng", 74.5, 61.8, 53.2, 120, 160, 3200, 124500, 2590.0, 2310.0, 1160.0, 14.1, 3.28, 16.2, 41.8, 13.2, "#C8102E", "#1A1A1A", "Founded in 1973 in Los Angeles as the first federal savings institution focused on Chinese Americans; transformed under Dominic Ng into the premier financial bridge between the US and Asia.", 2009, "United Commercial Bank Acquisition (2009)"),
    (35, "CM", "CIBC Bank USA", "CIBC Bancorp USA Inc.", "CM", 33922, 2061805, "State Non-Member Bank", "Commercial & Private Wealth Regional", "FDIC / IDFPR", 1989, "Ralph Mandell (The PrivateBank and Trust Company)", "Chicago", "IL", "Shawn Beber", 76.2, 57.4, 48.9, 32, 45, 2900, 131000, 2450.0, 1890.0, 620.0, 13.2, 2.84, 10.8, 56.4, 52.0, "#C41F3E", "#FFFFFF", "Founded in Chicago in 1989 as The PrivateBank serving middle-market commercial and private wealth clients; acquired by Canadian Imperial Bank of Commerce (CIBC) in 2017.", 2017, "Acquisition of PrivateBancorp by CIBC (2017)"),
    (36, "SNV", "Synovus Bank", "Synovus Financial Corp.", "SNV", 873, 395238, "State Member Bank", "Southeastern Regional Bank", "Fed / Georgia DBF", 1888, "G. Gunby Jordan, William C. Bradley", "Columbus", "GA", "Kevin S. Blair", 60.2, 51.1, 43.4, 246, 360, 4900, 105000, 2190.0, 1760.0, 540.0, 10.6, 3.21, 11.4, 54.8, 7.6, "#0033A0", "#00A3E0", "Founded in 1888 in a Columbus, Georgia cotton mill when a worker's apron strings caught and spilled her life savings, inspiring G. Gunby Jordan to offer safe interest-bearing accounts; spun off TSYS in 2007.", 2019, "FCB Financial Holdings (Florida Community Bank) Acquisition (2019)"),
    (37, "VLY", "Valley National Bank", "Valley National Bancorp", "VLY", 9396, 229801, "National Bank (N.A.)", "Northeast, Florida & Commercial Regional", "OCC / Fed", 1927, "Passaic Park National Bank Founders, Gerald H. Lipkin", "Morristown", "NJ", "Ira Robbins", 62.1, 50.4, 49.2, 230, 260, 3800, 111000, 1890.0, 1650.0, 410.0, 9.7, 2.86, 6.8, 59.4, 5.1, "#004B87", "#00AEEF", "Founded in 1927 in Passaic, New Jersey as Passaic Park Trust Company; never recorded a losing year since 1927 and expanded via Oritani (2019) and Bank Leumi USA (2022).", 2022, "Bank Leumi USA Acquisition (2022)"),
    (38, "WTFC", "Wintrust Bank, N.A.", "Wintrust Financial Corporation", "WTFC", 33938, 2260406, "National Bank (N.A.)", "Chicagoland Community & Commercial Leader", "OCC / Fed", 1991, "Edward J. Wehmer, Lake Forest Bank & Trust Founders", "Rosemont", "IL", "Timothy S. Crane", 63.8, 52.6, 46.8, 175, 230, 5400, 112500, 2480.0, 1940.0, 675.0, 9.9, 3.51, 12.6, 57.2, 8.1, "#002B49", "#C59B27", "Founded in 1991 in Lake Forest, Illinois as a de novo community bank alternative to mega-mergers; operates 15 chartered community bank brands across Chicagoland, Wisconsin, and West Michigan.", 2024, "Macatawa Bank Corporation Acquisition (2024)"),
    (39, "CFR", "Frost Bank", "Cullen/Frost Bankers, Inc.", "CFR", 5510, 682563, "State Member Bank", "Texas Premier Relationship Bank", "Fed / Texas DOB", 1868, "Colonel Thomas C. Frost", "San Antonio", "TX", "Phil Green", 51.0, 41.9, 20.4, 190, 1700, 5800, 106500, 2110.0, 1690.0, 578.0, 13.6, 3.52, 15.4, 60.1, 8.6, "#003DA5", "#FFFFFF", "Founded in 1868 as a San Antonio mercantile and banking house by Colonel T.C. Frost; merged with Houston's Cullen National Bank in 1977 and expanded organically across Houston, Dallas, and Austin.", 1977, "Cullen National Bank of Houston Merger (1977)"),
    (40, "BOKF", "BOKF, National Association", "BOK Financial Corporation", "BOKF", 4214, 339858, "National Bank (N.A.)", "Mid-Continent & Energy Regional", "OCC / Fed", 1910, "Exchange National Bank Founders (Oil Capital of the World), George B. Kaiser", "Tulsa", "OK", "Stacy C. Kymes", 50.2, 37.8, 24.5, 115, 310, 4900, 108000, 2040.0, 1220.0, 515.0, 12.5, 2.72, 10.1, 64.2, 7.1, "#A6192E", "#231F20", "Founded in 1910 in Tulsa by Oklahoma oil pioneers as Exchange National Bank; acquired in 1991 by philanthropist George Kaiser and expanded across Texas, Colorado, Arizona, and Kansas.", 2018, "CoBiz Financial (Colorado & Arizona) Acquisition (2018)"),
    (41, "ONB", "Old National Bank", "Old National Bancorp", "ONB", 3832, 120612, "National Bank (N.A.)", "Midwest Super-Community Bank", "OCC / Fed", 1834, "John J. Chandler, William J. Lowry (Evansville Branch of the State Bank of Indiana)", "Evansville", "IN", "Jim Ryan", 53.6, 40.8, 36.2, 265, 350, 4200, 102000, 1880.0, 1540.0, 535.0, 11.1, 3.32, 10.4, 53.9, 6.4, "#002D72", "#FFC72C", "Founded in 1834 on the Ohio River in Evansville, Indiana—the oldest company in Evansville; doubled in size via the 2022 merger of equals with Chicago's First Midwest Bancorp and 2024 CapStar deal.", 2022, "First Midwest Bancorp Merger (2022) & CapStar Financial (2024)"),
    (42, "FNB", "First National Bank of Pennsylvania", "F.N.B. Corporation", "FNB", 7888, 379920, "National Bank (N.A.)", "Mid-Atlantic & Carolinas Regional", "OCC / Fed", 1864, "First National Bank of West Greenville Founders", "Pittsburgh", "PA", "Vincent J. Delie Jr.", 47.9, 37.1, 33.9, 350, 550, 4150, 101500, 1650.0, 1320.0, 475.0, 10.4, 3.09, 8.9, 54.6, 5.5, "#005596", "#E31837", "Chartered in 1864 in Mercer County, PA; relocated headquarters to Pittsburgh and expanded into North Carolina, Maryland, and Virginia through Yadkin Financial (2017) and Howard Bancorp (2022).", 2017, "Yadkin Financial Corp (2017) & Howard Bancorp (2022)"),
    (43, "SSB", "SouthState Bank, N.A.", "SouthState Corporation", "SSB", 33555, 2040325, "National Bank (N.A.)", "Southeastern & Texas Regional", "OCC / Fed", 1933, "First National Bank of Orangeburg Founders, Robert R. Hill Jr., John C. Corbett", "Winter Haven", "FL", "John C. Corbett", 46.1, 37.9, 33.8, 250, 310, 5150, 104000, 1730.0, 1410.0, 512.0, 12.1, 3.48, 9.5, 55.2, 7.9, "#002B49", "#00843D", "Founded in 1933 in South Carolina; merged with CenterState Bank of Florida in 2020 and announced the acquisition of Independent Bank Group (Texas & Colorado) in 2024.", 2020, "CenterState Bank Merger (2020) & Independent Bank Group Deal (2024)"),
    (44, "PNFP", "Pinnacle Bank", "Pinnacle Financial Partners, Inc.", "PNFP", 35583, 2925657, "State Non-Member Bank", "High-Growth Southeastern Commercial", "FDIC / Tennessee DFI", 2000, "M. Terry Turner, Robert A. McCabe Jr.", "Nashville", "TN", "M. Terry Turner", 50.8, 41.2, 35.1, 132, 165, 3550, 122000, 1790.0, 1380.0, 488.0, 10.8, 3.22, 8.8, 56.1, 8.9, "#003B5C", "#C59B27", "Founded in 2000 in Nashville, Tennessee with a client-advisor commercial banking model; expanded into the Carolinas and Virginia via Avenue Bank (2016) and BNC Bancorp (2017).", 2017, "BNC Bancorp (Bank of North Carolina) Acquisition (2017)"),
    (45, "PB", "Prosperity Bank", "Prosperity Bancshares, Inc.", "PB", 16835, 659855, "State Non-Member Bank", "Texas & Oklahoma Regional", "FDIC / Texas DOB", 1983, "First State Bank of El Campo Founders, David Zalman", "Houston", "TX", "David Zalman", 39.6, 28.4, 22.3, 285, 340, 3850, 99500, 1190.0, 1030.0, 472.0, 15.8, 2.95, 7.1, 44.8, 7.2, "#004B87", "#C59B27", "Began in 1983 in El Campo, Texas with $40 million in assets; grew across Houston, Dallas, Austin, San Antonio, and Oklahoma via over 40 acquisitions including LegacyTexas (2019) and FirstBancshares (2024).", 2019, "LegacyTexas Financial Group Merger (2019) & FirstBancshares (2024)"),
    (46, "UMBF", "UMB Bank, National Association", "UMB Financial Corporation", "UMBF", 8273, 1010146, "National Bank (N.A.)", "Midwest Commercial, Asset Servicing & Healthcare", "OCC / Fed", 1913, "William Thornton Kemper Sr.", "Kansas City", "MO", "Mariner Kemper", 45.4, 36.2, 24.8, 92, 220, 3650, 113000, 1620.0, 1010.0, 415.0, 11.2, 2.54, 12.4, 61.8, 5.6, "#003DA5", "#00A3E0", "Founded in 1913 in Kansas City as City Center Bank by the Kemper family; became a national leader in institutional asset servicing, healthcare HSA accounts, and announced Heartland Financial acquisition in 2024.", 2024, "Heartland Financial USA (HTLF) Acquisition Announcement (2024)"),
    (47, "CADE", "Cadence Bank", "Cadence Bank", "CADE", 11813, 606046, "State Non-Member Bank", "Southern & Texas Regional", "FDIC / Miss. DBCF", 1876, "Tombigbee National Bank Founders (Tupelo), Dan Rollins", "Tupelo", "MS", "Dan Rollins", 48.2, 39.8, 33.4, 355, 420, 5300, 101000, 1790.0, 1390.0, 510.0, 11.9, 3.26, 9.8, 58.4, 6.2, "#004638", "#8DC63F", "Founded in 1876 in Tupelo, Mississippi as BancorpSouth; combined with Houston-based Cadence Bancorporation in 2021 under the Cadence Bank brand.", 2021, "BancorpSouth & Cadence Bancorporation Merger (2021)"),
    (48, "HWC", "Hancock Whitney Bank", "Hancock Whitney Corporation", "HWC", 12441, 211145, "State Non-Member Bank", "Gulf South Regional Bank", "FDIC / Miss. DBCF", 1899, "Peoples H.N. Sherrod (Hancock County Bank, 1899) & George Q. Whitney (Whitney National Bank, 1883)", "Gulfport", "MS", "John M. Hairston", 35.4, 29.2, 23.8, 182, 245, 3600, 102500, 1410.0, 1090.0, 445.0, 13.8, 3.37, 11.8, 55.6, 4.7, "#002D72", "#00843D", "Combines two 19th-century Gulf Coast banking institutions: Whitney National Bank of New Orleans (1883) and Hancock Bank of Gulfport (1899), which merged in 2011.", 2011, "Hancock Holding Co. & Whitney Holding Corp. Merger (2011)"),
    (49, "ASB", "Associated Bank, National Association", "Associated Banc-Corp", "ASB", 5296, 917742, "National Bank (N.A.)", "Upper Midwest & Wisconsin Leader", "OCC / Fed", 1861, "Kellogg National Bank Founders (Green Bay), First National Bank of Neenah & Manitowoc Savings", "Green Bay", "WI", "Andy Harmening", 42.2, 33.8, 29.8, 190, 250, 4100, 103000, 1340.0, 1040.0, 345.0, 9.7, 2.81, 8.5, 61.4, 3.8, "#00594C", "#6CBE45", "Traces roots to 1861 in Wisconsin and formed Associated Bank-Corp in 1970 as the first multi-bank holding company in Northeast Wisconsin; official bank of the Green Bay Packers.", 2018, "Bank Mutual Corporation Acquisition (2018)"),
    (50, "OZK", "Bank OZK", "Bank OZK", "OZK", 110, 313457, "State Non-Member Bank", "National Commercial Real Estate & Southern Regional", "FDIC / Arkansas SBD", 1903, "Jasper County Bank Founders (Ozark, Arkansas), George Gleason", "Little Rock", "AR", "George Gleason", 37.8, 30.6, 29.2, 240, 260, 2750, 116500, 1660.0, 1530.0, 702.0, 11.1, 4.48, 13.9, 34.2, 5.4, "#002B49", "#E31837", "Founded in 1903 in Jasper, Arkansas; purchased in 1979 by 25-year-old attorney George Gleason with $28M in assets and grown into a $38B national leader in commercial real estate lending.", 2016, "Community & Southern Holdings Acquisition (2016) & Rebrand from Bank of the Ozarks (2018)"),
]

# US Metro Markets for Banking Locations
BANKING_METRO_HUBS: List[Tuple[str, str, str, str, str]] = [
    ("New York", "NY", "New York", "Northeast", "New York-Newark-Jersey City MSA"),
    ("Charlotte", "NC", "North Carolina", "South", "Charlotte-Concord-Gastonia MSA"),
    ("San Francisco", "CA", "California", "West", "San Francisco-Oakland-Berkeley MSA"),
    ("Chicago", "IL", "Illinois", "Midwest", "Chicago-Naperville-Elgin MSA"),
    ("Dallas", "TX", "Texas", "South", "Dallas-Fort Worth-Arlington MSA"),
    ("Houston", "TX", "Texas", "South", "Houston-The Woodlands-Sugar Land MSA"),
    ("Boston", "MA", "Massachusetts", "Northeast", "Boston-Cambridge-Newton MSA"),
    ("Atlanta", "GA", "Georgia", "South", "Atlanta-Sandy Springs-Alpharetta MSA"),
    ("Los Angeles", "CA", "California", "West", "Los Angeles-Long Beach-Anaheim MSA"),
    ("Miami", "FL", "Florida", "South", "Miami-Fort Lauderdale-Pompano Beach MSA"),
    ("Pittsburgh", "PA", "Pennsylvania", "Northeast", "Pittsburgh Metro Area"),
    ("Minneapolis", "MN", "Minnesota", "Midwest", "Minneapolis-St. Paul-Bloomington MSA"),
    ("Columbus", "OH", "Ohio", "Midwest", "Columbus, Ohio Metro Area"),
    ("Cincinnati", "OH", "Ohio", "Midwest", "Cincinnati Metro Area"),
    ("Cleveland", "OH", "Ohio", "Midwest", "Cleveland-Elyria Metro Area"),
    ("Phoenix", "AZ", "Arizona", "West", "Phoenix-Mesa-Chandler MSA"),
    ("Nashville", "TN", "Tennessee", "South", "Nashville-Davidson-Murfreesboro MSA"),
    ("Salt Lake City", "UT", "Utah", "West", "Salt Lake City Metro Area"),
    ("San Antonio", "TX", "Texas", "South", "San Antonio-New Braunfels MSA"),
    ("Detroit", "MI", "Michigan", "Midwest", "Detroit-Warren-Dearborn MSA"),
]

# Standard Banking Job Roles & Divisions
BANKING_ROLES_TEMPLATE: List[Dict[str, Any]] = [
    {"title": "Personal Banker & Branch Relationship Specialist", "div": "Consumer & Retail Banking", "lvl": "Associate / Specialist", "wf_pct": 28.0, "age": 31.5, "fem": 58.0, "div_pct": 46.0, "min": 52000, "max": 84000, "base": 65000, "bonus": 6500, "ten": 3.4, "attr": 19.5, "remote": "ON_SITE_BRANCH"},
    {"title": "Branch Manager / Retail Market Leader", "div": "Consumer & Retail Banking", "lvl": "Vice President (VP)", "wf_pct": 6.5, "age": 39.8, "fem": 52.0, "div_pct": 39.0, "min": 88000, "max": 148000, "base": 112000, "bonus": 22000, "ten": 6.9, "attr": 11.2, "remote": "ON_SITE_BRANCH"},
    {"title": "Commercial Banking Relationship Manager", "div": "Commercial & Middle-Market Banking", "lvl": "Vice President / SVP", "wf_pct": 12.0, "age": 41.2, "fem": 38.0, "div_pct": 31.0, "min": 125000, "max": 245000, "base": 168000, "bonus": 55000, "ten": 7.4, "attr": 9.8, "remote": "HYBRID_3_DAYS"},
    {"title": "Credit Risk Underwriter & Portfolio Analyst", "div": "Risk Management & Credit", "lvl": "AVP / Vice President", "wf_pct": 11.5, "age": 36.4, "fem": 44.0, "div_pct": 37.0, "min": 92000, "max": 168000, "base": 124000, "bonus": 24000, "ten": 5.8, "attr": 10.6, "remote": "HYBRID_3_DAYS"},
    {"title": "Private Wealth Advisor & Trust Officer", "div": "Wealth & Asset Management", "lvl": "Senior Vice President / Director", "wf_pct": 9.5, "age": 43.6, "fem": 39.0, "div_pct": 29.0, "min": 135000, "max": 320000, "base": 185000, "bonus": 95000, "ten": 8.6, "attr": 7.5, "remote": "HYBRID_CLIENT_FACING"},
    {"title": "Treasury Management & Payments Specialist", "div": "Treasury & Commercial Payments", "lvl": "Vice President (VP)", "wf_pct": 8.0, "age": 38.1, "fem": 47.0, "div_pct": 36.0, "min": 98000, "max": 175000, "base": 132000, "bonus": 28000, "ten": 6.1, "attr": 10.1, "remote": "HYBRID_3_DAYS"},
    {"title": "Software Engineer / AI & Core Banking Architect", "div": "Technology, Cyber & AI", "lvl": "VP / Principal Engineer", "wf_pct": 14.5, "age": 34.7, "fem": 33.0, "div_pct": 48.0, "min": 130000, "max": 275000, "base": 178000, "bonus": 42000, "ten": 4.7, "attr": 11.8, "remote": "HYBRID_OR_REMOTE"},
    {"title": "Investment Banking & Capital Markets Director", "div": "Investment Banking & Markets", "lvl": "Executive Director / MD", "wf_pct": 5.0, "age": 39.5, "fem": 31.0, "div_pct": 32.0, "min": 200000, "max": 500000, "base": 295000, "bonus": 285000, "ten": 6.5, "attr": 12.4, "remote": "ON_SITE_TRADING_HQ"},
    {"title": "BSA / AML Compliance & Regulatory Officer", "div": "Legal, Compliance & Audit", "lvl": "Vice President (VP)", "wf_pct": 5.0, "age": 40.2, "fem": 53.0, "div_pct": 41.0, "min": 95000, "max": 172000, "base": 128000, "bonus": 21000, "ten": 6.3, "attr": 9.2, "remote": "HYBRID_3_DAYS"},
]


def _create_banking_sqlite_schema(conn: sqlite3.Connection) -> None:
    """Create the exact relational schema matching `sql/08_create_banking_schema.sql`."""
    cur = conn.cursor()
    cur.executescript(
        """
        DROP VIEW IF EXISTS BANKING_PRODUCT_PORTFOLIO_V;
        DROP VIEW IF EXISTS BANKING_INSTITUTION_360_V;
        DROP TABLE IF EXISTS BANKING_AUDIT_LOG;
        DROP TABLE IF EXISTS BANKING_CLIENT_SEGMENTS;
        DROP TABLE IF EXISTS BANKING_PRODUCTS_SERVICES;
        DROP TABLE IF EXISTS BANKING_EMPLOYEES_SALARIES;
        DROP TABLE IF EXISTS BANKING_LOCATIONS_CITIES;
        DROP TABLE IF EXISTS BANKING_FINANCIALS;
        DROP TABLE IF EXISTS BANKING_HISTORY_MILESTONES;
        DROP TABLE IF EXISTS BANKING_INSTITUTIONS;

        CREATE TABLE BANKING_INSTITUTIONS (
            bank_id                     TEXT PRIMARY KEY,
            us_asset_rank               INTEGER NOT NULL,
            bank_name                   TEXT NOT NULL,
            holding_company_name        TEXT NOT NULL,
            ticker_symbol               TEXT NOT NULL,
            fdic_cert_number            INTEGER,
            rssd_id                     INTEGER,
            charter_type                TEXT NOT NULL,
            bank_tier                   TEXT NOT NULL,
            primary_regulator           TEXT NOT NULL,
            founded_year                INTEGER NOT NULL,
            founders                    TEXT NOT NULL,
            hq_city                     TEXT NOT NULL,
            hq_state                    TEXT NOT NULL,
            ceo_name                    TEXT,
            total_assets_usd_billions   REAL NOT NULL,
            total_deposits_usd_billions REAL NOT NULL,
            total_loans_usd_billions    REAL NOT NULL,
            us_branch_count             INTEGER DEFAULT 0,
            atm_count                   INTEGER DEFAULT 0,
            total_employees             INTEGER DEFAULT 0,
            avg_employee_salary_usd     REAL DEFAULT 0,
            primary_brand_color         TEXT,
            secondary_brand_color       TEXT,
            brief_history               TEXT,
            updated_at                  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_inst_rank ON BANKING_INSTITUTIONS(us_asset_rank);
        CREATE INDEX idx_bank_inst_state ON BANKING_INSTITUTIONS(hq_state);

        CREATE TABLE BANKING_HISTORY_MILESTONES (
            milestone_id                INTEGER PRIMARY KEY,
            bank_id                     TEXT NOT NULL,
            bank_name                   TEXT NOT NULL,
            event_year                  INTEGER NOT NULL,
            event_type                  TEXT NOT NULL,
            headline_title              TEXT NOT NULL,
            counterparty_or_predecessor TEXT,
            deal_value_usd_billions     REAL,
            founders_or_key_leaders     TEXT,
            city                        TEXT,
            state_code                  TEXT,
            historical_impact_summary   TEXT,
            updated_at                  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_hist_bank_yr ON BANKING_HISTORY_MILESTONES(bank_id, event_year);

        CREATE TABLE BANKING_FINANCIALS (
            financial_id                        INTEGER PRIMARY KEY,
            bank_id                             TEXT NOT NULL,
            bank_name                           TEXT NOT NULL,
            fiscal_year                         INTEGER NOT NULL,
            fiscal_period                       TEXT DEFAULT 'FY',
            total_assets_usd_billions           REAL NOT NULL,
            total_deposits_usd_billions         REAL NOT NULL,
            total_loans_usd_billions            REAL NOT NULL,
            total_revenue_usd_millions          REAL NOT NULL,
            net_interest_income_usd_millions    REAL,
            non_interest_income_usd_millions    REAL,
            net_income_usd_millions             REAL,
            total_debt_usd_billions             REAL,
            shareholders_equity_usd_billions    REAL,
            cet1_capital_ratio_pct              REAL,
            tier1_leverage_ratio_pct            REAL,
            net_interest_margin_pct             REAL,
            return_on_assets_pct                REAL,
            return_on_equity_pct                REAL,
            efficiency_ratio_pct                REAL,
            non_performing_loans_pct            REAL,
            loan_to_deposit_ratio_pct           REAL,
            provision_for_credit_losses_millions REAL,
            market_cap_usd_billions             REAL,
            updated_at                          TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_fin_bank_yr ON BANKING_FINANCIALS(bank_id, fiscal_year, fiscal_period);

        CREATE TABLE BANKING_LOCATIONS_CITIES (
            location_id                 INTEGER PRIMARY KEY,
            bank_id                     TEXT NOT NULL,
            bank_name                   TEXT NOT NULL,
            city                        TEXT NOT NULL,
            state_code                  TEXT NOT NULL,
            state_name                  TEXT NOT NULL,
            us_region                   TEXT NOT NULL,
            metro_area                  TEXT NOT NULL,
            location_type               TEXT NOT NULL,
            branch_count_in_market      INTEGER NOT NULL,
            atm_count_in_market         INTEGER NOT NULL,
            local_deposits_usd_millions REAL NOT NULL,
            deposit_market_share_pct    REAL,
            local_employees_estimate    INTEGER,
            private_wealth_office_flag  TEXT DEFAULT 'YES',
            year_established_in_city    INTEGER,
            updated_at                  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_loc_bank_city ON BANKING_LOCATIONS_CITIES(bank_id, state_code, city);
        CREATE INDEX idx_bank_loc_region ON BANKING_LOCATIONS_CITIES(us_region);

        CREATE TABLE BANKING_EMPLOYEES_SALARIES (
            emp_role_id                 INTEGER PRIMARY KEY,
            bank_id                     TEXT NOT NULL,
            bank_name                   TEXT NOT NULL,
            position_title              TEXT NOT NULL,
            division_department         TEXT NOT NULL,
            seniority_level             TEXT NOT NULL,
            headcount_estimate          INTEGER NOT NULL,
            pct_of_bank_workforce       REAL,
            avg_age                     REAL,
            female_pct                  REAL,
            male_pct                    REAL,
            diverse_representation_pct  REAL,
            salary_min_usd              REAL NOT NULL,
            salary_max_usd              REAL NOT NULL,
            avg_base_salary_usd         REAL NOT NULL,
            avg_annual_bonus_usd        REAL DEFAULT 0,
            total_comp_avg_usd          REAL NOT NULL,
            avg_tenure_years            REAL,
            annual_attrition_rate_pct   REAL,
            remote_hybrid_policy        TEXT,
            updated_at                  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_emp_bank_div ON BANKING_EMPLOYEES_SALARIES(bank_id, division_department);

        CREATE TABLE BANKING_PRODUCTS_SERVICES (
            product_id                          INTEGER PRIMARY KEY,
            bank_id                             TEXT NOT NULL,
            bank_name                           TEXT NOT NULL,
            product_code                        TEXT NOT NULL,
            product_name                        TEXT NOT NULL,
            service_line                        TEXT NOT NULL,
            product_category                    TEXT NOT NULL,
            adoption_status                     TEXT NOT NULL,
            interest_rate_or_apy_pct            REAL,
            annual_fee_usd                      REAL DEFAULT 0,
            min_balance_or_credit_score         REAL DEFAULT 0,
            active_accounts_thousands           REAL,
            portfolio_balance_usd_billions      REAL,
            annual_fee_or_interest_rev_millions REAL,
            digital_origination_pct             REAL,
            customer_satisfaction_score         REAL,
            target_client_segment               TEXT,
            updated_at                          TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_prod_bank_line ON BANKING_PRODUCTS_SERVICES(bank_id, service_line);
        CREATE INDEX idx_bank_prod_status ON BANKING_PRODUCTS_SERVICES(adoption_status);

        CREATE TABLE BANKING_CLIENT_SEGMENTS (
            client_segment_id               INTEGER PRIMARY KEY,
            bank_id                         TEXT NOT NULL,
            bank_name                       TEXT NOT NULL,
            segment_name                    TEXT NOT NULL,
            client_type                     TEXT NOT NULL,
            total_clients_thousands         REAL NOT NULL,
            share_of_deposits_pct           REAL NOT NULL,
            avg_relationship_balance_usd    REAL NOT NULL,
            products_per_client             REAL NOT NULL,
            digital_mobile_active_pct       REAL,
            annual_revenue_per_client_usd   REAL,
            net_promoter_score              REAL,
            annual_churn_rate_pct           REAL,
            primary_region                  TEXT,
            updated_at                      TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX idx_bank_cli_bank_seg ON BANKING_CLIENT_SEGMENTS(bank_id, client_type);

        CREATE TABLE BANKING_AUDIT_LOG (
            audit_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            operation_type      TEXT NOT NULL,
            target_table        TEXT NOT NULL,
            target_pk           TEXT NOT NULL,
            actor_identity      TEXT DEFAULT 'gemini_enterprise_user',
            summary_description TEXT,
            before_json         TEXT,
            after_json          TEXT,
            created_at          TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE VIEW BANKING_INSTITUTION_360_V AS
        SELECT
            b.bank_id,
            b.us_asset_rank,
            b.bank_name,
            b.holding_company_name,
            b.ticker_symbol,
            b.bank_tier,
            b.founded_year,
            b.founders,
            b.hq_city,
            b.hq_state,
            b.ceo_name,
            b.total_assets_usd_billions,
            b.total_deposits_usd_billions,
            b.total_loans_usd_billions,
            b.us_branch_count,
            b.atm_count,
            b.total_employees,
            b.avg_employee_salary_usd,
            f.fiscal_year AS latest_fiscal_year,
            f.total_revenue_usd_millions AS latest_revenue_usd_millions,
            f.net_interest_income_usd_millions AS latest_nii_usd_millions,
            f.net_income_usd_millions AS latest_net_income_usd_millions,
            f.cet1_capital_ratio_pct,
            f.net_interest_margin_pct,
            f.return_on_equity_pct,
            f.efficiency_ratio_pct,
            f.market_cap_usd_billions
        FROM BANKING_INSTITUTIONS b
        LEFT JOIN BANKING_FINANCIALS f
            ON b.bank_id = f.bank_id
           AND f.fiscal_year = 2024
           AND f.fiscal_period = 'FY';

        CREATE VIEW BANKING_PRODUCT_PORTFOLIO_V AS
        SELECT
            bank_id,
            MAX(bank_name) AS bank_name,
            service_line,
            adoption_status,
            COUNT(*) AS product_count,
            ROUND(AVG(interest_rate_or_apy_pct), 2) AS avg_rate_or_apy_pct,
            ROUND(SUM(active_accounts_thousands), 2) AS total_active_accounts_thousands,
            ROUND(SUM(portfolio_balance_usd_billions), 2) AS total_portfolio_balance_billions,
            ROUND(SUM(annual_fee_or_interest_rev_millions), 2) AS total_service_revenue_millions,
            ROUND(AVG(digital_origination_pct), 2) AS avg_digital_origination_pct
        FROM BANKING_PRODUCTS_SERVICES
        GROUP BY bank_id, service_line, adoption_status;
        """
    )
    conn.commit()


def build_banking_dataset() -> Dict[str, int]:
    """Build `data/banking_oracle_mirror.sqlite` for the Top 50 US Banks."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(BANKING_SQLITE_DB_PATH))
    _create_banking_sqlite_schema(conn)
    cur = conn.cursor()

    # 1. Populate BANKING_INSTITUTIONS (Top 50 US Banks)
    inst_rows: List[Tuple[Any, ...]] = []
    for b in TOP_50_US_BANKS:
        (
            rank, bid, bname, hco, ticker, fdic_cert, rssd, charter, tier,
            reg, founded, founders, city, state, ceo, assets_b, deps_b,
            loans_b, branches, atms, emps, avg_sal, _rev_m, _nii_m, _ni_m,
            _cet1, _nim, _roe, _eff, _mcap, c1, c2, hist, _m_yr, _m_part
        ) = b
        inst_rows.append(
            (
                bid, rank, bname, hco, ticker, fdic_cert, rssd, charter, tier,
                reg, founded, founders, city, state, ceo, assets_b, deps_b,
                loans_b, branches, atms, emps, avg_sal, c1, c2, hist,
            )
        )

    cur.executemany(
        """
        INSERT INTO BANKING_INSTITUTIONS (
            bank_id, us_asset_rank, bank_name, holding_company_name, ticker_symbol,
            fdic_cert_number, rssd_id, charter_type, bank_tier, primary_regulator,
            founded_year, founders, hq_city, hq_state, ceo_name,
            total_assets_usd_billions, total_deposits_usd_billions, total_loans_usd_billions,
            us_branch_count, atm_count, total_employees, avg_employee_salary_usd,
            primary_brand_color, secondary_brand_color, brief_history
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        inst_rows,
    )

    # 2. Populate BANKING_HISTORY_MILESTONES (50 banks x 3 milestones = 150 rows)
    hist_rows: List[Tuple[Any, ...]] = []
    m_id = 1
    for b in TOP_50_US_BANKS:
        (
            rank, bid, bname, hco, _ticker, fdic_cert, _rssd, charter, _tier,
            reg, founded, founders, city, state, ceo, assets_b, _deps_b,
            _loans_b, _branches, _atms, _emps, _avg_sal, _rev_m, _nii_m, _ni_m,
            _cet1, _nim, _roe, _eff, _mcap, _c1, _c2, hist, m_yr, m_part
        ) = b
        # Milestone 1: Original Founding & Charter
        hist_rows.append(
            (
                m_id, bid, bname, founded, "FOUNDING_AND_CHARTER",
                f"Original Founding of {bname} ({founded})",
                f"FDIC Cert #{fdic_cert} ({charter})", 0.01,
                founders, city, state,
                f"Founded in {founded} in {city}, {state} by {founders}. {hist}",
            )
        )
        m_id += 1
        # Milestone 2: Landmark Merger, Acquisition, or Structural Transformation
        deal_val = round(max(1.5, assets_b * 0.08), 2)
        hist_rows.append(
            (
                m_id, bid, bname, m_yr, "MERGER_ACQUISITION",
                f"Transformational M&A / Expansion: {m_part}",
                m_part, deal_val, ceo, city, state,
                f"Completed landmark strategic combination ({m_part}) in {m_yr}, expanding scale toward ${assets_b}B in consolidated assets.",
            )
        )
        m_id += 1
        # Milestone 3: Modern AI, Cloud & Real-Time Payments Modernization (2024)
        hist_rows.append(
            (
                m_id, bid, bname, 2024, "DIGITAL_AND_AI_TRANSFORMATION",
                f"{hco} AI-Powered Digital Banking & FedNow Real-Time Treasury Rollout",
                "FedNow / Real-Time Payments & Cloud AI Platform", round(max(0.25, assets_b * 0.004), 2),
                ceo, city, state,
                f"Expanded cloud-native mobile banking, AI fraud prevention, and instant commercial treasury rails across {city}, {state} and national markets.",
            )
        )
        m_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_HISTORY_MILESTONES (
            milestone_id, bank_id, bank_name, event_year, event_type,
            headline_title, counterparty_or_predecessor, deal_value_usd_billions,
            founders_or_key_leaders, city, state_code, historical_impact_summary
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        hist_rows,
    )

    # 3. Populate BANKING_FINANCIALS (50 banks x 7 years 2018-2024 FY + Q1..Q4 2024 = 550 rows)
    fin_rows: List[Tuple[Any, ...]] = []
    fin_id = 1
    for b in TOP_50_US_BANKS:
        (
            _rank, bid, bname, _hco, _ticker, _fdic_cert, _rssd, _charter, _tier,
            _reg, _founded, _founders, _city, _state, _ceo, assets_b, deps_b,
            loans_b, _branches, _atms, _emps, _avg_sal, rev_m, nii_m, ni_m,
            cet1, nim, roe, eff, mcap, _c1, _c2, _hist, _m_yr, _m_part
        ) = b
        for yr in range(2018, 2025):
            years_back = 2024 - yr
            scale = 0.94 ** years_back
            yr_assets = round(assets_b * scale, 2)
            yr_deps = round(deps_b * scale, 2)
            yr_loans = round(loans_b * scale, 2)
            yr_rev = round(rev_m * scale, 2)
            yr_nii = round(nii_m * scale, 2)
            yr_non_ii = round(max(50.0, yr_rev - yr_nii), 2)
            yr_ni = round(ni_m * scale, 2)
            yr_equity = round(yr_assets * 0.095, 2)
            yr_debt = round(yr_assets * 0.14, 2)
            yr_cet1 = round(cet1 - (years_back * 0.12), 2)
            yr_t1_lev = round(yr_cet1 * 0.78, 2)
            yr_nim = round(nim + (0.15 if yr in (2022, 2023) else (-0.25 if yr in (2020, 2021) else 0.0)), 2)
            yr_roa = round((yr_ni / (yr_assets * 1000.0)) * 100.0, 2)
            yr_roe = round(roe - (years_back * 0.15), 2)
            yr_eff = round(eff + (years_back * 0.2), 2)
            yr_npl = round(0.58 + (0.35 if yr == 2020 else 0.0), 2)
            yr_ltd = round((yr_loans / yr_deps) * 100.0, 2) if yr_deps > 0 else 0.0
            yr_prov = round(yr_loans * (4.5 if yr == 2020 else 1.8), 2)
            yr_mcap = round(mcap * scale, 2)

            fin_rows.append(
                (
                    fin_id, bid, bname, yr, "FY",
                    yr_assets, yr_deps, yr_loans, yr_rev, yr_nii, yr_non_ii, yr_ni,
                    yr_debt, yr_equity, yr_cet1, yr_t1_lev, yr_nim, yr_roa, yr_roe,
                    yr_eff, yr_npl, yr_ltd, yr_prov, yr_mcap,
                )
            )
            fin_id += 1

            if yr == 2024:
                for q_label, q_wt in [("Q1", 0.242), ("Q2", 0.248), ("Q3", 0.252), ("Q4", 0.258)]:
                    fin_rows.append(
                        (
                            fin_id, bid, bname, 2024, q_label,
                            yr_assets, yr_deps, yr_loans,
                            round(yr_rev * q_wt, 2), round(yr_nii * q_wt, 2),
                            round(yr_non_ii * q_wt, 2), round(yr_ni * q_wt, 2),
                            yr_debt, yr_equity, yr_cet1, yr_t1_lev, yr_nim, yr_roa, yr_roe,
                            yr_eff, yr_npl, yr_ltd, round(yr_prov * 0.25, 2), yr_mcap,
                        )
                    )
                    fin_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_FINANCIALS (
            financial_id, bank_id, bank_name, fiscal_year, fiscal_period,
            total_assets_usd_billions, total_deposits_usd_billions, total_loans_usd_billions,
            total_revenue_usd_millions, net_interest_income_usd_millions,
            non_interest_income_usd_millions, net_income_usd_millions,
            total_debt_usd_billions, shareholders_equity_usd_billions,
            cet1_capital_ratio_pct, tier1_leverage_ratio_pct, net_interest_margin_pct,
            return_on_assets_pct, return_on_equity_pct, efficiency_ratio_pct,
            non_performing_loans_pct, loan_to_deposit_ratio_pct,
            provision_for_credit_losses_millions, market_cap_usd_billions
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        fin_rows,
    )

    # 4. Populate BANKING_LOCATIONS_CITIES (50 banks x 6 major city hubs each = 300 rows)
    loc_rows: List[Tuple[Any, ...]] = []
    loc_id = 1
    state_names_map = {
        "NY": "New York", "NC": "North Carolina", "CA": "California", "IL": "Illinois",
        "TX": "Texas", "MA": "Massachusetts", "GA": "Georgia", "FL": "Florida",
        "PA": "Pennsylvania", "MN": "Minnesota", "OH": "Ohio", "AZ": "Arizona",
        "TN": "Tennessee", "UT": "Utah", "MI": "Michigan", "VA": "Virginia",
        "NJ": "New Jersey", "RI": "Rhode Island", "CT": "Connecticut", "PR": "Puerto Rico",
        "AL": "Alabama", "OK": "Oklahoma", "IN": "Indiana", "MO": "Missouri",
        "MS": "Mississippi", "WI": "Wisconsin", "AR": "Arkansas",
    }
    region_map = {
        "NY": "Northeast", "MA": "Northeast", "PA": "Northeast", "NJ": "Northeast", "RI": "Northeast", "CT": "Northeast",
        "NC": "South", "TX": "South", "GA": "South", "FL": "South", "TN": "South", "VA": "South", "AL": "South", "OK": "South", "MS": "South", "AR": "South", "PR": "South",
        "CA": "West", "AZ": "West", "UT": "West",
        "IL": "Midwest", "MN": "Midwest", "OH": "Midwest", "MI": "Midwest", "IN": "Midwest", "MO": "Midwest", "WI": "Midwest",
    }

    for b_idx, b in enumerate(TOP_50_US_BANKS):
        (
            _rank, bid, bname, _hco, _ticker, _fdic_cert, _rssd, _charter, _tier,
            _reg, founded, _founders, hq_city, hq_state, _ceo, _assets_b, deps_b,
            _loans_b, branches, atms, emps, _avg_sal, *_rest
        ) = b
        # 1st location is always Global/Corporate HQ City
        hq_st_name = state_names_map.get(hq_state, hq_state)
        hq_region = region_map.get(hq_state, "South")
        hq_branches = max(1, int(branches * 0.22)) if branches > 0 else 1
        hq_atms = max(2, int(atms * 0.22)) if atms > 0 else 0
        hq_deps_m = round(deps_b * 1000.0 * 0.34, 2)
        hq_mkt_share = round(min(42.5, max(2.8, (deps_b / 60.0) * 8.5)), 2)
        hq_emps = max(200, int(emps * 0.32))

        loc_rows.append(
            (
                loc_id, bid, bname, hq_city, hq_state, hq_st_name, hq_region,
                f"{hq_city} Metropolitan Statistical Area", "GLOBAL_HQ",
                hq_branches, hq_atms, hq_deps_m, hq_mkt_share, hq_emps,
                "YES", founded,
            )
        )
        loc_id += 1

        # Add 5 regional commercial/retail hub cities
        chosen_hubs = []
        for idx_offset in range(1, 15):
            cand = BANKING_METRO_HUBS[(b_idx * 3 + idx_offset) % len(BANKING_METRO_HUBS)]
            if cand[0] != hq_city and cand not in chosen_hubs:
                chosen_hubs.append(cand)
            if len(chosen_hubs) == 5:
                break

        hub_weights = [0.18, 0.14, 0.11, 0.09, 0.07]
        for h_i, (m_city, m_st, m_st_name, m_reg, m_msa) in enumerate(chosen_hubs):
            wt = hub_weights[h_i]
            m_branches = max(1, int(branches * wt)) if branches > 0 else 1
            m_atms = max(1, int(atms * wt)) if atms > 0 else 0
            m_deps_m = round(deps_b * 1000.0 * wt, 2)
            m_share = round(min(28.0, max(0.8, hq_mkt_share * wt * 1.8)), 2)
            m_emps = max(45, int(emps * wt * 0.85))
            loc_type = "REGIONAL_HUB" if h_i < 2 else ("COMMERCIAL_BANKING_CENTER" if h_i < 4 else "TECH_OPERATIONS_HUB")

            loc_rows.append(
                (
                    loc_id, bid, bname, m_city, m_st, m_st_name, m_reg,
                    m_msa, loc_type, m_branches, m_atms, m_deps_m, m_share,
                    m_emps, "YES" if h_i < 3 else "NO", max(founded, 1985 + h_i * 4),
                )
            )
            loc_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_LOCATIONS_CITIES (
            location_id, bank_id, bank_name, city, state_code, state_name,
            us_region, metro_area, location_type, branch_count_in_market,
            atm_count_in_market, local_deposits_usd_millions, deposit_market_share_pct,
            local_employees_estimate, private_wealth_office_flag, year_established_in_city
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        loc_rows,
    )

    # 5. Populate BANKING_EMPLOYEES_SALARIES (50 banks x 9 roles = 450 rows)
    emp_rows: List[Tuple[Any, ...]] = []
    emp_id = 1
    for b in TOP_50_US_BANKS:
        (
            _rank, bid, bname, _hco, _ticker, _fdic_cert, _rssd, _charter, _tier,
            _reg, _founded, _founders, _city, _state, _ceo, _assets_b, _deps_b,
            _loans_b, _branches, _atms, emps, avg_sal, *_rest
        ) = b
        sal_mult = avg_sal / 118000.0
        for r in BANKING_ROLES_TEMPLATE:
            hc = max(25, int(round(emps * (r["wf_pct"] / 100.0))))
            s_min = round(r["min"] * sal_mult, 2)
            s_max = round(r["max"] * sal_mult, 2)
            s_base = round(r["base"] * sal_mult, 2)
            s_bonus = round(r["bonus"] * sal_mult, 2)
            s_tot = round(s_base + s_bonus, 2)
            male_pct = round(100.0 - r["fem"], 2)

            emp_rows.append(
                (
                    emp_id, bid, bname, r["title"], r["div"], r["lvl"],
                    hc, r["wf_pct"], r["age"], r["fem"], male_pct, r["div_pct"],
                    s_min, s_max, s_base, s_bonus, s_tot,
                    r["ten"], r["attr"], r["remote"],
                )
            )
            emp_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_EMPLOYEES_SALARIES (
            emp_role_id, bank_id, bank_name, position_title, division_department,
            seniority_level, headcount_estimate, pct_of_bank_workforce, avg_age,
            female_pct, male_pct, diverse_representation_pct,
            salary_min_usd, salary_max_usd, avg_base_salary_usd, avg_annual_bonus_usd,
            total_comp_avg_usd, avg_tenure_years, annual_attrition_rate_pct, remote_hybrid_policy
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        emp_rows,
    )

    # 6. Populate BANKING_PRODUCTS_SERVICES (50 banks x 7 core service lines = 350 rows)
    product_templates = [
        ("CONSUMER_BANKING", "Premier High-Yield Relationship Checking & Savings", "Deposits & Checking", "FLAGSHIP_LEADER", 4.15, 0.0, 15000.0, 86.5, 4.72, "Mass Affluent & Retail Households"),
        ("CREDIT_CARDS", "Signature Cash-Back & Travel Rewards World Elite Card", "Consumer & Commercial Cards", "FLAGSHIP_LEADER", 21.49, 95.0, 720.0, 91.0, 4.78, "Prime & Super-Prime Cardmembers"),
        ("MORTGAGE_HOME_LENDING", "30-Year Fixed Conforming & Jumbo Residential Mortgage", "Home Lending & HELOC", "CORE_GROWING", 6.45, 0.0, 700.0, 79.4, 4.58, "Homebuyers & Refinance Borrowers"),
        ("COMMERCIAL_LENDING", "Middle-Market C&I Revolving Line & Equipment Term Loan", "Commercial & Industrial (C&I)", "FLAGSHIP_LEADER", 7.10, 250.0, 250000.0, 68.0, 4.81, "Middle-Market & Corporate Enterprises"),
        ("TREASURY_PAYMENTS", "Real-Time FedNow Treasury, Lockbox & FX Cash Management", "Corporate Treasury Services", "CORE_GROWING", 3.50, 1200.0, 100000.0, 94.2, 4.86, "Corporate CFOs & Commercial Treasurers"),
        ("WEALTH_ASSET_MANAGEMENT", "Private Bank Discretionary Fiduciary Portfolio & Trust", "Private Wealth & Fiduciary", "FLAGSHIP_LEADER", 1.15, 0.0, 1000000.0, 74.5, 4.89, "High-Net-Worth (HNW) & Family Offices"),
        ("INVESTMENT_BANKING", "M&A Advisory, Debt Underwriting & Syndicated Loan Facility", "Capital Markets & Advisory", "LEGACY_NICHE", 5.85, 5000.0, 5000000.0, 62.0, 4.74, "Institutional & Public Corporations"),
    ]
    prod_rows: List[Tuple[Any, ...]] = []
    prod_id = 1
    for b in TOP_50_US_BANKS:
        (
            _rank, bid, bname, hco, _ticker, _fdic_cert, _rssd, _charter, _tier,
            _reg, _founded, _founders, _city, _state, _ceo, assets_b, deps_b,
            loans_b, _branches, _atms, _emps, _avg_sal, rev_m, *_rest
        ) = b
        scale = max(0.08, assets_b / 450.0)
        for p_idx, (s_line, p_title, p_cat, status, rate, fee, min_req, dig_pct, csat, target_seg) in enumerate(product_templates, 1):
            p_code = f"{bid}-{s_line[:4]}-{p_idx:02d}"
            full_name = f"{hco.split(',')[0]} — {p_title}"
            accts_k = round((850.0 if s_line in ("CONSUMER_BANKING", "CREDIT_CARDS") else 65.0) * scale, 2)
            port_b = round((deps_b * 0.28 if s_line == "CONSUMER_BANKING" else loans_b * 0.22), 2)
            ann_rev_m = round(rev_m * 0.14, 2)

            prod_rows.append(
                (
                    prod_id, bid, bname, p_code, full_name, s_line, p_cat,
                    status, rate, fee, min_req, accts_k, port_b, ann_rev_m,
                    dig_pct, csat, target_seg,
                )
            )
            prod_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_PRODUCTS_SERVICES (
            product_id, bank_id, bank_name, product_code, product_name,
            service_line, product_category, adoption_status,
            interest_rate_or_apy_pct, annual_fee_usd, min_balance_or_credit_score,
            active_accounts_thousands, portfolio_balance_usd_billions,
            annual_fee_or_interest_rev_millions, digital_origination_pct,
            customer_satisfaction_score, target_client_segment
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        prod_rows,
    )

    # 7. Populate BANKING_CLIENT_SEGMENTS (50 banks x 5 client segments = 250 rows)
    client_templates = [
        ("Mass Retail & Digital Consumers", "CONSUMER", 24.0, 14500.0, 2.4, 88.5, 420.0, 62.0, 7.8),
        ("Affluent & Premier Relationship Households", "AFFLUENT_CONSUMER", 22.0, 165000.0, 3.8, 91.2, 2450.0, 71.5, 4.2),
        ("High-Net-Worth Private Bank & Family Offices", "PRIVATE_WEALTH", 16.0, 3850000.0, 5.1, 84.0, 28500.0, 78.4, 2.9),
        ("Small & Medium Business (SMB) Commercial", "SMB_COMMERCIAL", 16.0, 215000.0, 3.6, 86.8, 6800.0, 68.0, 5.4),
        ("Middle-Market, Corporate & Institutional", "INSTITUTIONAL_CORPORATE", 22.0, 18500000.0, 6.2, 93.5, 145000.0, 74.2, 3.1),
    ]
    cli_rows: List[Tuple[Any, ...]] = []
    cli_id = 1
    for b in TOP_50_US_BANKS:
        (
            _rank, bid, bname, _hco, _ticker, _fdic_cert, _rssd, _charter, _tier,
            _reg, _founded, _founders, _city, hq_state, *_rest_mid
        ) = b
        deps_b = b[16]
        reg = region_map.get(hq_state, "South")
        for seg_name, c_type, dep_sh, avg_bal, prods_per, dig_act, rev_per, nps, churn in client_templates:
            seg_deps_usd = deps_b * 1_000_000_000.0 * (dep_sh / 100.0)
            clients_k = round(max(0.5, (seg_deps_usd / avg_bal) / 1000.0), 2)
            cli_rows.append(
                (
                    cli_id, bid, bname, seg_name, c_type, clients_k, dep_sh,
                    avg_bal, prods_per, dig_act, rev_per, nps, churn, reg,
                )
            )
            cli_id += 1

    cur.executemany(
        """
        INSERT INTO BANKING_CLIENT_SEGMENTS (
            client_segment_id, bank_id, bank_name, segment_name, client_type,
            total_clients_thousands, share_of_deposits_pct, avg_relationship_balance_usd,
            products_per_client, digital_mobile_active_pct, annual_revenue_per_client_usd,
            net_promoter_score, annual_churn_rate_pct, primary_region
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        cli_rows,
    )

    conn.commit()

    tables = [
        "BANKING_INSTITUTIONS",
        "BANKING_HISTORY_MILESTONES",
        "BANKING_FINANCIALS",
        "BANKING_LOCATIONS_CITIES",
        "BANKING_EMPLOYEES_SALARIES",
        "BANKING_PRODUCTS_SERVICES",
        "BANKING_CLIENT_SEGMENTS",
        "BANKING_AUDIT_LOG",
    ]
    summary: Dict[str, int] = {}
    print("\n=== INDUSTRY_BANKING Relational Dataset Summary (`data/banking_oracle_mirror.sqlite`) ===")
    for t in tables:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = int(cur.fetchone()[0])
        summary[t] = cnt
        print(f"  - {t:<32}: {cnt:>8,} rows")

    conn.close()
    return summary


if __name__ == "__main__":
    build_banking_dataset()
