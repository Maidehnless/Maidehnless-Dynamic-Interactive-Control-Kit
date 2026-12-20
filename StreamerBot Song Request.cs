using System;
using System.IO;
using System.Net;
using System.Text;
using Newtonsoft.Json.Linq;

public class CPHInline
{
    // Only enable once the reward was created in Streamer.bot and tested.
    private const bool AutoManagePoints = false;
    private const string Endpoint = "http://127.0.0.1:8787/api/song-request";

    public bool Execute()
    {
        string input, redemption, reward, user;
        CPH.TryGetArg("rawInput", out input);
        CPH.TryGetArg("redemptionId", out redemption);
        CPH.TryGetArg("rewardId", out reward);
        CPH.TryGetArg("user", out user);
        if (String.IsNullOrWhiteSpace(user)) user = "viewer";
        string status = "uncertain", message = "Bridge unavailable; check before retrying.";
        string title = "", artists = "";
        bool duplicate = false;
        if (String.IsNullOrWhiteSpace(redemption))
        {
            CPH.LogWarn("D.I.C.K: no redemptionId; use a real reward trigger.");
            CPH.SetArgument("songRequestStatus", "not_sent");
            return true;
        }
        try
        {
            string path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "IntrovertCafeSpotify", "request-key.txt");
            string key = File.ReadAllText(path).Trim();
            var payload = new JObject {
                ["redemption_id"] = redemption, ["viewer"] = user, ["input"] = input ?? ""
            };
            byte[] bytes = Encoding.UTF8.GetBytes(payload.ToString(Newtonsoft.Json.Formatting.None));
            var request = (HttpWebRequest)WebRequest.Create(Endpoint);
            request.Method = "POST"; request.ContentType = "application/json";
            request.Headers["Authorization"] = "Bearer " + key;
            request.Proxy = null; request.AllowAutoRedirect = false;
            request.Timeout = 25000; request.ReadWriteTimeout = 25000;
            request.ContentLength = bytes.Length;
            using (var stream = request.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
            using (var response = (HttpWebResponse)request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
            {
                var data = JObject.Parse(reader.ReadToEnd());
                status = (string)data["status"] ?? "uncertain";
                message = (string)data["message"] ?? "No confirmation";
                title = (string)data["title"] ?? "";
                artists = (string)data["artists"] ?? "";
                duplicate = (bool?)data["duplicate"] ?? false;
            }
        }
        catch (Exception e)
        {
            CPH.LogWarn("D.I.C.K request not confirmed: " + e.GetType().Name);
        }
        CPH.SetArgument("songRequestStatus", status);
        CPH.SetArgument("songRequestTitle", title);
        CPH.SetArgument("songRequestArtists", artists);
        CPH.SetArgument("songRequestMessage", message);
        CPH.SetArgument("songRequestDuplicate", duplicate);
        if (duplicate)
        {
            CPH.LogInfo("D.I.C.K: redemption already processed; no duplicate queue or chat message.");
            return true;
        }
        string chat = status == "queued"
            ? "@" + user + " added " + (String.IsNullOrWhiteSpace(title) ? "a song" : title) + (String.IsNullOrWhiteSpace(artists) ? "" : " — " + artists) + " to the Spotify queue!"
            : "@" + user + " song request: " + message;
        if (AutoManagePoints && !String.IsNullOrWhiteSpace(reward))
        {
            try
            {
                bool done = false;
                if (status == "queued") done = CPH.TwitchRedemptionFulfill(reward, redemption);
                else if (status == "rejected") done = CPH.TwitchRedemptionCancel(reward, redemption);
                if (done && status == "rejected") chat += " Points refunded.";
                if (!done && (status == "queued" || status == "rejected"))
                    CPH.LogWarn("D.I.C.K: could not update redemption; check reward queue manually.");
            }
            catch (Exception ex) { CPH.LogWarn("D.I.C.K redemption update failed: " + ex.GetType().Name); }
        }
        // Never automatically refund ambiguous or timed-out operations.
        CPH.SendMessage(chat.Replace("\r", " ").Replace("\n", " "), true, true);
        return true;
    }
}
