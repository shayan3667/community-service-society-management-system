USE css_management;
GO
IF OBJECT_ID('dbo.WeeklyTask', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.WeeklyTask (
        task_id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL REFERENCES dbo.AppUser(user_id) ON DELETE CASCADE,
        title NVARCHAR(160) NOT NULL,
        due_date DATE NOT NULL,
        kind VARCHAR(10) NOT NULL CHECK (kind IN ('Task', 'Drive', 'Shift')),
        color VARCHAR(10) NOT NULL CHECK (color IN ('lemon', 'rose', 'mint', 'lavender')),
        done BIT NOT NULL DEFAULT 0
    );
    CREATE INDEX ix_weekly_task_date ON dbo.WeeklyTask(due_date, user_id);
END
GO
