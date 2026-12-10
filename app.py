import json
import re
import zipfile

import pandas as pd
import streamlit as st

# Paths inside the Instagram export. Big accounts get several followers_N.json files.
FOLLOWERS_RE = re.compile(r"(?:^|/)followers_and_following/followers_\d+\.json$")
FOLLOWING_RE = re.compile(r"(?:^|/)followers_and_following/following\.json$")
# If the oldest follower is this much newer than the oldest followed account,
# the export most likely does not cover "All time".
TRUNCATION_THRESHOLD_SECONDS = 90 * 24 * 3600


def load_export(zip_file):
    """Read followers and following straight from the ZIP, without writing to disk.

    Returns two lists of (username, timestamp). Raises ValueError if the expected
    files are missing, and zipfile.BadZipFile / JSON errors for corrupt input.
    """
    with zipfile.ZipFile(zip_file, "r") as zip_ref:
        names = zip_ref.namelist()
        followers_files = [n for n in names if FOLLOWERS_RE.search(n)]
        following_files = [n for n in names if FOLLOWING_RE.search(n)]
        if not followers_files or not following_files:
            raise ValueError("followers/following files not found in the ZIP")

        followers = []
        for name in followers_files:
            for item in json.loads(zip_ref.read(name)):
                entries = item.get("string_list_data") or []
                if entries and entries[0].get("value"):
                    followers.append((entries[0]["value"], entries[0].get("timestamp")))

        following = []
        data = json.loads(zip_ref.read(following_files[0]))
        for item in data.get("relationships_following", []):
            if item.get("title"):
                entries = item.get("string_list_data") or [{}]
                following.append((item["title"], entries[0].get("timestamp")))

    return followers, following


st.set_page_config(page_title="Instagram Analysis", page_icon="📊")
st.title("Who’s Not Following You Back on Instagram? 😎")
st.header(
    "Time to clean up your following list! Find out who isn’t following you back. 🔍"
)

# Privacy policy and terms of use
agree = st.checkbox(
    "I agree to use this app and to the [Streamlit's privacy policy](https://streamlit.io/privacy-policy)."
)

if not agree:
    st.warning("You must agree to the terms before using the app.")
    st.warning(
        """
         Your data remains private and is automatically deleted after the analysis.
        """,
        icon="⚠️",
    )
    st.stop()

# For adding date and time to the file names when downloading
timestamp = pd.Timestamp("now")
timestamp = timestamp.strftime("%Y%m%d_%H%M%S")

# Import the whole connections folder
connections = st.file_uploader("Upload ZIP file here", type=["zip"], key="connections")
if not connections:
    st.info(
        """Please, download your data from the Instagram app and upload the ZIP here.

        How to Download Your Instagram Data 🤔

        1. Open the Instagram app.
        2. Go to your profile.
        3. Tap the three lines in the top right corner.
        4. Tap "Accounts Centre".
        5. Tap "Your information and permissions".
        6. Tap "Export your information".
        7. Tap "Create export".
        8. Tap "Export to device".
        9. Select "Customise information"
        10. Scroll down to the "Connections" section and select ONLY "Followers and following".
        11. ⚠️ Set the date range to "All time" (important! Otherwise older followers are missing and the result will be wrong).
        12. ⚠️ Select the JSON format (important!).
        13. Tap "Start Export".
        14. Wait for the email and download the ZIP file from Instagram ⏳.
        15. Upload the ZIP file here, and Voilà! 🎉

        Note: The email may take some time to arrive, depending on the size of your data. 🕒
        """,
        icon="ℹ️",
    )

    st.warning(
        """
         Your data remains private and is automatically deleted after the analysis.
        """,
        icon="⚠️",
    )
    st.caption(
        "[Where does st.file_uploader store uploaded files and when do they get deleted?](https://docs.streamlit.io/knowledge-base/using-streamlit/where-file-uploader-store-when-deleted)"
    )

if connections:
    # Read followers and following directly from the ZIP (nothing is written to disk)
    try:
        followers, following = load_export(connections)
    except (ValueError, zipfile.BadZipFile, KeyError, AttributeError, TypeError):
        st.error("Please make sure the ZIP file you uploaded is correct.")
        st.stop()
    st.success("ZIP file uploaded successfully.")

    # Warn if the export looks truncated (date range other than "All time")
    follower_times = [t for _, t in followers if t]
    following_times = [t for _, t in following if t]
    if follower_times and following_times:
        oldest_follower = min(follower_times)
        oldest_following = min(following_times)
        if oldest_follower - oldest_following > TRUNCATION_THRESHOLD_SECONDS:
            st.warning(
                f"Your oldest follower in this file dates back to "
                f"{pd.to_datetime(oldest_follower, unit='s'):%d/%m/%Y}, but the oldest "
                f"account you follow dates back to "
                f"{pd.to_datetime(oldest_following, unit='s'):%d/%m/%Y}. "
                'The export probably does not cover "All time", so many users listed '
                "below may actually follow you. Export your data again with the date "
                'range set to "All time".'
            )

    # Get sets of followers and following
    following_set = {username for username, _ in following}
    followers_set = {username for username, _ in followers}

    # Users who don't follow back
    do_not_follow_back = following_set - followers_set
    df_not_following_back = pd.DataFrame(list(do_not_follow_back), columns=["username"])

    # Sort alphabetically
    df_not_following_back = df_not_following_back.sort_values(
        by="username"
    ).reset_index(drop=True)

    st.subheader(str(len(df_not_following_back)) + " users/pages don't follow you back")
    st.dataframe(df_not_following_back, height=200)

    # Download CSV file
    st.markdown(
        "Save this file now and check for new unfollowers later (in a month for example). 🔄"
    )

    st.download_button(
        "Download the list",
        df_not_following_back.to_csv(index=False).encode("utf-8"),
        timestamp + "_not_following_back.csv",
        "text/csv",
    )

    # Compare with previous data
    previous_data = st.checkbox("I have the previous data to compare with.")
    if previous_data:
        previous_data = st.file_uploader(
            "Upload previous not following back data", type=["csv"], key="previous_data"
        )
        if previous_data:
            df_not_following_back_previous = pd.read_csv(previous_data)
            df_not_following_back_diff = df_not_following_back[
                ~df_not_following_back["username"].isin(
                    df_not_following_back_previous["username"]
                )
            ]

            # Sort alphabetically
            df_not_following_back_diff = df_not_following_back_diff.sort_values(
                by="username"
            )

            st.subheader(
                str(len(df_not_following_back_diff))
                + " newly detected Not Following Back users/pages"
            )
            # Display the difference if there is any
            if df_not_following_back_diff.empty:
                st.info("No new users detected! :smile:")
            else:
                st.dataframe(df_not_following_back_diff)

    # Clear cache
    st.cache_data.clear()
    st.cache_resource.clear()
