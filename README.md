# joshi7479_website
<img width="1859" height="981" alt="Screenshot_20261220_163624" src="https://github.com/user-attachments/assets/78c92523-cc66-4238-8bc8-2fc1231182fe" />
The souce code of my own website (joshi7479.fyi). 

How to set it up for yourself?

If you want to use the source code for your own site, feel free to do so. Please remember that I have the rights for my Images, so please don't use them.

I recommend setting it up on a raspberry pi and tunneling via cloudflare (for free)!

So lets start (This one is for Linux/Debian)!

1. Create a new directory in /var/www. I named it meineseite, because I´m from Germany, but if you can change some code, what I think if you fork this project, this shouldn't be a problem.
2. Open the directory in a terminal (cd /var/www/meineseite)
3. Bring all files into the directory you need.
4. Lets start with the server setup: execute sudo nano /opt/webservers/server.py
5. Copy the whole server.py into it.
6. Now create a new file called /etc/webserver.env. (needed for the /administration side)
7. Write in it:
    WEB_USER=<you name>
    WEB_PASS=<your password>
8. Lock the file to the root user: sudo chmod 600 /etc/webserver.env
9. sudo systemctl edit --force --full side_service.service
10. Fill in the content from the service file in the src directory. (Change directory name if you didn't use meineseite)
11. sudo systemctl daemon-reload
12. sudo systemctl enable side_service.service
13. sudo systemctl start side_service.service
14. sudo chown -R www-data:www-data /var/www/meineseite
15. sudo chmod -R a+rX /var/www/meineseite

The side is now running on 127.0.0.1:8090. You can now tunnel this port. If the side should be visible for other people in your home internet, change the ip in the server.py from 127.0.0.1 to 0.0.0.0.

You should now see your side and can log in on /administration.

Made by Joshi7479 with HTML, CSS, Python and Javascript.
