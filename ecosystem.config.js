const basePath = "/root/carepay-be";
const venvPython = `${basePath}/venv/bin/python`;
const venvCelery = `${basePath}/venv/bin/celery`;

module.exports = {
    apps: [
        {
            name: 'carepay-be',
            script: venvPython,
            args: "-m uvicorn main:app --host 0.0.0.0 --port 8000",
            watch: false,
            cwd: basePath,
            exec_mode: "fork",
            env_file: "/etc/carepay/app.env",
            kill_timeout: 5000,
            listen_timeout: 10000,
            restart_delay: 10000,
            shutdown_with_message: true,
        },

        {
            name: "carepay-celery-worker",
            script: venvCelery,
            args: "-A app.workers.celery_worker worker -l info --concurrency=2 --prefetch-multiplier=2 -Q celery,reconciliation,default",
            interpreter: venvPython,
            exec_mode: "fork",
            instances: 1,
            autorestart: true,
            watch: false,
            cwd: basePath,
            env_file: "/etc/carepay/app.env",
            log_date_format: "YYYY-MM-DD HH:mm:ss",
        },

        {
            name: "carepay-celery-beat",
            script: venvCelery,
            args: "-A app.workers.celery_worker beat --loglevel=info",
            interpreter: venvPython,
            exec_mode: "fork",
            autorestart: true,
            watch: false,
            cwd: basePath,
            env_file: "/etc/carepay/app.env",
            log_date_format: "YYYY-MM-DD HH:mm:ss"
        },

        {
            name: "carepay-celery-flower",
            script: venvCelery,
            args: `-A app.workers.celery_worker flower --address=0.0.0.0 --port=1088 --persistent=True --db=${basePath}/flower.db --max_tasks=10000`,
            interpreter: venvPython,
            exec_mode: "fork",
            instances: 1,
            autorestart: true,
            watch: false,
            cwd: basePath,
            env_file: "/etc/carepay/app.env",
            log_date_format: "YYYY-MM-DD HH:mm:ss"
        }
    ]
}
