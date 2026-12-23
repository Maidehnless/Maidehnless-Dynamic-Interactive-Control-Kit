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
        string status = "uncertain", message = "Request not confirmed. Check Spotify queue before retrying.";
        string title = "", artists = "";
        bool duplicate = false;
        if (String.IsNullOrWhiteSpace(redemption))
        {
            CPH.LogWarn("D.I.C.K: no redemptionId; use a real reward trigger.");
            CPH.SetArgument("songRequestStatus", "not_sent");
            return true;
        }
        string requestId = redemption;
        string stage = "read_key";
        CPH.LogInfo("D.I.C.K request id=" + requestId + " starting");
        try
        {
            string path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "IntrovertCafeSpotify", "request-key.txt");
            string key = File.ReadAllText(path).Trim();
            var payload = new JObject {
                ["redemption_id"] = redemption, ["viewer"] = user, ["input"] = input ?? ""
            };
            byte[] bytes = Encoding.UTF8.GetBytes(payload.ToString(Newtonsoft.Json.Formatting.None));
            stage = "http_send";
            var request = (HttpWebRequest)WebRequest.Create(Endpoint);
            request.Method = "POST"; request.ContentType = "application/json";
            request.Headers["Authorization"] = "Bearer " + key;
            request.Proxy = null; request.AllowAutoRedirect = false;
            request.Timeout = 25000; request.ReadWriteTimeout = 25000;
            request.ContentLength = bytes.Length;
            using (var stream = request.GetRequestStream()) stream.Write(bytes, 0, bytes.Length);
            stage = "http_response";
            using (var response = (HttpWebResponse)request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
            {
                stage = "json_response";
                var data = JObject.Parse(reader.ReadToEnd());
                status = (string)data["status"] ?? "uncertain";
                message = (string)data["message"] ?? "No confirmation";
                title = (string)data["title"] ?? "";
                artists = (string)data["artists"] ?? "";
                duplicate = (bool?)data["duplicate"] ?? false;
            }
        }
        catch (WebException e)
        {
            var response = e.Response as HttpWebResponse;
            int httpCode = response == null ? 0 : (int)response.StatusCode;
            CPH.LogWarn("D.I.C.K id=" + requestId + " stage=" + stage + " transport=" + e.Status + " http=" + httpCode);
            if (response != null) response.Close();
            if (httpCode == 403)
                message = "Local bridge authentication failed. Check the request key and installation.";
            else if (httpCode == 400)
                message = "Bridge rejected the request format.";
            else if (httpCode != 0)
                message = "Bridge returned HTTP " + httpCode + ". Check the queue and bridge log.";
            else if (e.Status == WebExceptionStatus.Timeout)
                message = "Song request timed out. Check the queue before retrying.";
            else if (e.Status == WebExceptionStatus.ConnectFailure)
                message = "Cannot connect to the local bridge. Check that it is running.";
            else
                message = "Local request connection failed (" + e.Status + "). Check the queue before retrying.";
        }
        catch (Exception e)
        {
            CPH.LogWarn("D.I.C.K id=" + requestId + " stage=" + stage + " error=" + e.GetType().Name);
            if (stage == "read_key") message = "Unable to read the local request key. Check the bridge installation.";
            else if (stage == "json_response") message = "Bridge response could not be read. Check the queue before retrying.";
        }
        CPH.LogInfo("D.I.C.K id=" + requestId + " result=" + status + " duplicate=" + duplicate);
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
