"""Community panels and administration."""
from io import BytesIO

import pyodbc
from PIL import Image, ImageOps, UnidentifiedImageError
from flask import abort, flash, g, redirect, render_template, request, send_file, session, url_for


def register(app, query, saved, forms):
    records = {kind: (table, pk, back) for kind, (table, pk, back, fields) in forms.items()}
    records.update(task=("WeeklyTask", "task_id", "dashboard"),
                   photo=("CampaignPhoto", "photo_id", "community"),
                   feedback=("SocietyFeedback", "feedback_id", "community"),
                   account=("AppUser", "user_id", "community"))

    def campaign_access():
        user = session["user"]
        if user["role"] == "NGO":
            return "c.ngo_id = ?", (user["ngo_id"],)
        if user["role"] == "Volunteer":
            return ("EXISTS (SELECT 1 FROM VolunteerAssignment a WHERE a.campaign_id=c.campaign_id AND a.volunteer_id=?)",
                    (user["volunteer_id"],))
        return "1=1", ()

    @app.route("/records/<kind>/<int:row_id>/delete", methods=["GET", "POST"])
    def remove_record(kind, row_id):
        if kind not in records:
            abort(404)
        table, pk, back = records[kind]
        if not query(f"SELECT {pk} FROM {table} WHERE {pk}=?", (row_id,)):
            abort(404)
        if kind == "account" and row_id == session["user"]["user_id"]:
            abort(403)
        if kind == "volunteer":
            return redirect(url_for("delete_volunteer", volunteer_id=row_id), code=307)
        if request.method == "POST":
            try:
                if kind == "ngo":
                    query("DELETE FROM WeeklyTask WHERE assigned_ngo=?", (row_id,))
                query(f"DELETE FROM {table} WHERE {pk}=?", (row_id,))
                saved(f"{kind.title()} deleted.")
            except pyodbc.Error:
                g.db.rollback()
                flash("Deletion blocked. Check linked records and campaign balances before trying again.", "error")
            return redirect(url_for(back))
        return render_template("remove_record.html", kind=kind, row_id=row_id, back=back)

    @app.get("/community")
    def community():
        scope, args = campaign_access()
        admin = session["user"]["role"] == "Admin"
        return render_template("community.html",
            campaigns=query(f"""SELECT c.campaign_id,c.title,c.cash_goal,b.cash_donated FROM DriveCampaign c
                JOIN vw_campaign_cash_balance b ON b.campaign_id=c.campaign_id WHERE {scope} ORDER BY c.title""", args),
            team=query("""SELECT v.name,e.position,e.tenure_year,v.dept FROM ExecutiveMember e
                JOIN Volunteer v ON v.volunteer_id=e.volunteer_id ORDER BY e.tenure_year DESC,e.exec_id"""),
            photos=query(f"""SELECT p.photo_id,p.caption,p.author,c.title FROM CampaignPhoto p
                JOIN DriveCampaign c ON c.campaign_id=p.campaign_id WHERE {scope} ORDER BY p.photo_id DESC""", args),
            feedbacks=query("SELECT feedback_id,author,body FROM SocietyFeedback " +
                ("" if admin else "WHERE author_id=? ") + "ORDER BY feedback_id DESC",
                () if admin else (session["user"]["user_id"],)),
            people=query("""SELECT u.user_id,u.username,u.role,v.name,v.dept,v.semester,v.cms_id,v.phone,v.email,
                n.ngo_name,n.city,n.contact_phone,n.focal_person,h.verified_hours FROM AppUser u
                LEFT JOIN Volunteer v ON v.volunteer_id=u.volunteer_id
                LEFT JOIN vw_volunteer_hours h ON h.volunteer_id=v.volunteer_id
                LEFT JOIN PartnerNGO n ON n.ngo_id=u.ngo_id
                UNION ALL SELECT NULL,NULL,'Volunteer',v.name,v.dept,v.semester,v.cms_id,v.phone,v.email,
                NULL,NULL,NULL,NULL,h.verified_hours FROM Volunteer v JOIN vw_volunteer_hours h ON h.volunteer_id=v.volunteer_id
                WHERE NOT EXISTS(SELECT 1 FROM AppUser u WHERE u.volunteer_id=v.volunteer_id)
                ORDER BY role,username""") if admin else [])

    @app.post("/community/feedback")
    def feedback():
        body = request.form.get("body", "").strip()
        if not 1 <= len(body) <= 1000:
            abort(400)
        query("INSERT INTO SocietyFeedback(author,body,author_id) VALUES (?,?,?)", (session["user"]["username"], body, session["user"]["user_id"]))
        saved("Feedback submitted.")
        return redirect(url_for("community") + "#feedback")

    @app.post("/community/goals/<int:campaign_id>")
    def goal(campaign_id):
        amount = request.form.get("goal", type=int)
        if not amount or not 1 <= amount <= 2147483647:
            abort(400)
        if not query("SELECT campaign_id FROM DriveCampaign WHERE campaign_id=?", (campaign_id,)):
            abort(404)
        query("UPDATE DriveCampaign SET cash_goal=? WHERE campaign_id=?", (amount, campaign_id))
        saved("Campaign goal updated.")
        return redirect(url_for("community") + "#goals")

    @app.post("/community/photos")
    def upload_photo():
        scope, args = campaign_access()
        campaign_id = request.form.get("campaign_id", type=int)
        if not query(f"SELECT campaign_id FROM DriveCampaign c WHERE c.campaign_id=? AND {scope}", (campaign_id, *args)):
            abort(403)
        upload = request.files.get("picture")
        caption = request.form.get("caption", "").strip()
        if not upload or not 1 <= len(caption) <= 160:
            abort(400)
        try:
            with Image.open(upload.stream, formats=["JPEG", "PNG", "WEBP"]) as original:
                if original.width * original.height > 20000000:
                    raise ValueError()
                original.thumbnail((1600, 1600))
                image = ImageOps.exif_transpose(original).convert("RGB")
                image.info.clear()
                stream = BytesIO()
                image.save(stream, "JPEG", quality=85)
        except (ValueError, OSError, Image.DecompressionBombError, UnidentifiedImageError):
            flash("Choose a JPEG, PNG or WebP image under 20 megapixels.", "error")
            return redirect(url_for("community") + "#media")
        # Store the normalized image without copying binary content into the Show SQL log.
        g.db.execute("INSERT INTO CampaignPhoto(campaign_id,author,caption,picture) VALUES (?,?,?,?)",
                     campaign_id, session["user"]["username"], caption, stream.getvalue())
        g.db.commit()
        flash("Campaign photo uploaded.", "ok")
        return redirect(url_for("community") + "#media")

    @app.get("/community/photos/<int:photo_id>")
    def photo(photo_id):
        scope, args = campaign_access()
        result = query(f"""SELECT p.picture FROM CampaignPhoto p JOIN DriveCampaign c
            ON c.campaign_id=p.campaign_id WHERE p.photo_id=? AND {scope}""", (photo_id, *args))
        if not result:
            abort(404)
        return send_file(BytesIO(result[0]["picture"]), mimetype="image/jpeg")
