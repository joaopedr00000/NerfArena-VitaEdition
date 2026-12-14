    // A y-monotone polygon has exactly one edge on each side of every
    // active row. Verify this on rounded, clipped row numbers first. Walk
    // both sides in scan order, preserving the original x += step rounding.
    if (options.pairs && !options.check && bottom-top>=8) {
        int row[MaxVertices], first=-1, last=-1, travel=0;
        for(int i=0;i<n;++i) {
            row[i]=std::clamp(int(sy[i]+0.5f),top,bottom);
            if(row[i]==top)first=i;
            if(row[i]==bottom)last=i;
            if(i)travel+=std::abs(row[i]-row[i-1]);
        }
        travel+=std::abs(row[n-1]-row[0]);
        if(first>=0 && last>=0 && travel==2*(bottom-top)) {
            struct Edge52 {int to,end;float x,step;};
            Edge52 a{first,top,0,0},b=a;
            auto advance=[&](Edge52& edge,int direction,int y) {
                int i,j=edge.to;
                do {
                    i=j;
                    j+=direction;
                    if(j==n)j=0;
                    if(j<0)j=n-1;
                } while(row[j]==y);
                edge.to=j;edge.end=row[j];
                edge.step=(sx[j]-sx[i])/(sy[j]-sy[i]);
                edge.x=sx[i]+edge.step*(y+0.5f-sy[i])+0.5f;
            };
            const int16_t left=(int16_t)std::min(VitaKeepX0,ViewportWidth);
            const int16_t right=(int16_t)std::min(VitaKeepX1,ViewportWidth);
            bool visible=false;
            int y=top;
            while(y<bottom) {
                if(y==a.end)advance(a,1,y);
                if(y==b.end)advance(b,-1,y);
                const int stop=std::min(a.end,b.end);
                for(;y<stop;++y,a.x+=a.step,b.x+=b.step) {
                    if(VitaUseBits && VitaBits.RowClosed(y))continue;
                    const int16_t l=std::max(left,(int16_t)std::min(a.x,b.x));
                    const int16_t r=std::min(right,(int16_t)std::max(a.x,b.x));
                    if(l>=r)continue;
                    visible|=DrawSpan((int16_t)y,l,r,solid);
                    if(visible && !solid)return true;
                }
            }
            VITA_LAP(ClipSpans);
            return visible;
        }
    }
