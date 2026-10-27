"""Launch Label Studio with session-password rotation and startup diagnostics."""


def main():
    import faulthandler,os,signal,sys
    from .auth import rotate_shared_password
    faulthandler.enable()
    if hasattr(signal,'SIGUSR1'):
        faulthandler.register(signal.SIGUSR1,all_threads=True)
    from label_studio import server
    original_create_user=server._create_user
    def create_user_with_session_password(args,config):
        user=original_create_user(args,config)
        return rotate_shared_password(user,os.environ.get('LABEL_STUDIO_PASSWORD'))
    # Label Studio 1.23.2 preserves an existing user's password by default.
    # Change its password hash on every launch, including restored databases.
    server._create_user=create_user_with_session_password
    sys.argv=['label-studio']+sys.argv[1:]
    return server.main()


if __name__=='__main__':
    import sys
    sys.exit(main())
